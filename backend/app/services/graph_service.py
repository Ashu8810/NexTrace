"""Deterministic bounded traversal and inspection of a scoped projection."""

import re
from collections import Counter, deque

import networkx as nx
from fastapi import HTTPException

from ..schemas import knowledge_graph as g
from .graph_nodes import node_details, node_id, public_node
from .graph_projection import GraphProjection
from .graph_semantics import ENTITY_LABELS, FILTERS, FRESHNESS_STATES, RELATIONSHIPS, SCOPE_NOTE, TEMPORAL_NOTE


def reference(context):
    return {**context.reference, "company_id": str(context.id)}


def edge_key(value: str):
    prefix, identifier = value.split(":")
    return ({"edge": 0, "opportunity": 1, "activity_product": 2}[prefix], int(identifier))


def parse_node(projection: GraphProjection, value: str) -> int:
    match = re.fullmatch(r"entity:([1-9][0-9]{0,18})", value)
    if not match or int(match[1]) not in projection.graph:
        raise HTTPException(404, "Graph item not found in this account context")
    return int(match[1])


def metadata(projection: GraphProjection) -> g.GraphMetadata:
    node_counts = Counter(projection.rows[key][0] for key in projection.graph.nodes)
    edge_counts = Counter(edge.relationship_type for edge in projection.edges.values())
    legends = []
    for name, (label, nature, interpretation) in RELATIONSHIPS.items():
        origin = "foreign_key_projection" if name == "ACTIVITY_REFERENCES_PRODUCT" else "stored_opportunity_projection" if name == "STORED_OPPORTUNITY" else "stored_graph_edge"
        legends.append(g.RelationshipLegend(relationship_type=name, label=label, relationship_nature=nature,
                                            origin=origin, available_count=edge_counts[name], interpretation=interpretation))
    return g.GraphMetadata(
        node_types=[g.EntityLegend(entity_kind=name, label=label, available_count=node_counts[name]) for name, label in ENTITY_LABELS.items()],
        relationship_types=legends, confidence_states=["verified", "probable", "uncertain", "rejected"],
        lifecycle_states=sorted({edge.status for edge in projection.edges.values() if edge.status is not None}),
        freshness_states=FRESHNESS_STATES, filters=FILTERS,
        scope_node_count=projection.graph.number_of_nodes(), scope_edge_count=projection.graph.number_of_edges(),
        scope_note=SCOPE_NOTE, temporal_note=TEMPORAL_NOTE, unsupported_relationship_count=projection.unsupported_count)


def graph_metadata(context):
    projection = GraphProjection(context)
    return g.MetadataResponse(**reference(context), root_node_id=node_id(context.id), metadata=metadata(projection))


def node(context, identifier: str):
    projection = GraphProjection(context)
    key = parse_node(projection, identifier)
    details, source = node_details(projection, key)
    return g.NodeResponse(**reference(context), node=public_node(projection, key, projection.graph.degree(key) > 0),
                          details=details, source=source)


def edge(context, identifier: str):
    projection = GraphProjection(context)
    if identifier not in projection.edges:
        raise HTTPException(404, "Graph item not found in this account context")
    return g.EdgeResponse(**reference(context), edge=projection.edges[identifier])


def filtered_graph(projection, filters: g.AppliedFilters):
    for name in filters.relationship_types:
        if name not in RELATIONSHIPS:
            raise HTTPException(422, "Unsupported relationship type filter")
    statuses = {edge.status for edge in projection.edges.values() if edge.status is not None}
    if set(filters.lifecycle_states) - statuses:
        raise HTTPException(422, "Unsupported lifecycle state filter for this account projection")
    if set(filters.freshness_states) - set(FRESHNESS_STATES):
        raise HTTPException(422, "Unsupported freshness state filter")
    graph = projection.graph.copy()
    if filters.node_types:
        graph.remove_nodes_from([key for key in graph if key != projection.context.id and projection.rows[key][0] not in filters.node_types])
    removed = []
    for a, b, key in graph.edges(keys=True):
        edge = projection.edges[key]
        if ((filters.relationship_types and edge.relationship_type not in filters.relationship_types)
            or (filters.relationship_natures and edge.relationship_nature not in filters.relationship_natures)
            or (filters.confidence_states and edge.confidence_status not in filters.confidence_states)
            or (filters.lifecycle_states and edge.status not in filters.lifecycle_states)
            or (filters.freshness_states and edge.freshness_status not in filters.freshness_states)
            or (filters.min_confidence is not None and (edge.confidence is None or edge.confidence < filters.min_confidence))
            or (filters.eligible is not None and edge.eligible is not filters.eligible)):
            removed.append((a, b, key))
    graph.remove_edges_from(removed)
    component = nx.node_connected_component(graph.to_undirected(as_view=True), projection.context.id)
    return graph.subgraph(component).copy()


def bfs(view, center: int, depth: int):
    queue = deque([center])
    distance = {center: 0}
    parents = {}
    order = []
    while queue:
        key = queue.popleft()
        order.append(key)
        if distance[key] == depth:
            continue
        for neighbor in sorted(view.neighbors(key)):
            if neighbor not in distance:
                distance[neighbor] = distance[key] + 1
                parents[neighbor] = key
                queue.append(neighbor)
    return order, parents


def connecting_edge(graph, a: int, b: int) -> str:
    keys = [*graph.get_edge_data(a, b, default={}), *graph.get_edge_data(b, a, default={})]
    return min(keys, key=edge_key)


def neighborhood(context, depth=1, max_nodes=60, max_edges=120,
                 filters: g.AppliedFilters | None = None, center: str | None = None):
    projection = GraphProjection(context)
    anchor = parse_node(projection, center) if center else context.id
    filters = filters or g.AppliedFilters()
    graph = filtered_graph(projection, filters)
    if anchor not in graph:
        raise HTTPException(422, "Expansion node has no connecting path under the applied filters")
    view = graph.to_undirected(as_view=True)
    # Deterministic BFS root path; expansion never returns a disconnected root.
    _, root_parents = bfs(view, context.id, len(graph)) if anchor != context.id else ([], {})
    path = [anchor]
    while path[-1] != context.id:
        path.append(root_parents[path[-1]])
    path.reverse()
    if len(path) > max_nodes or len(path) - 1 > max_edges:
        raise HTTPException(422, "Graph limits cannot retain the focal company and expansion path")
    order, parents = bfs(view, anchor, depth)
    available = set(order) | set(path)
    candidates = sorted([(a, b, key) for a, b, key in graph.edges(keys=True)
                         if a in available and b in available], key=lambda item: edge_key(item[2]))
    selected = set(path)
    selected_edges = {connecting_edge(graph, a, b) for a, b in zip(path, path[1:])}
    for key in order:
        if key in selected:
            continue
        if len(selected) >= max_nodes or len(selected_edges) >= max_edges:
            break
        parent = parents[key]
        if parent in selected:
            selected.add(key)
            selected_edges.add(connecting_edge(graph, parent, key))
    for a, b, key in candidates:
        if len(selected_edges) >= max_edges:
            break
        if a in selected and b in selected:
            selected_edges.add(key)
    nodes = []
    for key in [context.id, *sorted(selected - {context.id})]:
        incident = {edge_id for _, _, edge_id in graph.in_edges(key, keys=True)} | {edge_id for _, _, edge_id in graph.out_edges(key, keys=True)}
        nodes.append(public_node(projection, key, bool(incident - selected_edges)))
    edges = [projection.edges[key] for key in sorted(selected_edges, key=edge_key)]
    return g.GraphResponse(**reference(context), root_node_id=node_id(context.id), center_node_id=node_id(anchor),
        depth=depth, max_nodes=max_nodes, max_edges=max_edges, nodes=nodes, edges=edges, applied_filters=filters,
        returned_node_count=len(nodes), returned_edge_count=len(edges), available_node_count=len(available),
        available_edge_count=len(candidates), metadata=metadata(projection),
        truncation=g.Truncation(nodes_omitted=len(available) - len(nodes), edges_omitted=len(candidates) - len(edges),
            node_limit_reached=len(nodes) == max_nodes and len(nodes) < len(available),
            edge_limit_reached=len(edges) == max_edges and len(edges) < len(candidates),
            depth_limited=len(available) < len(graph),
            has_more=len(nodes) < len(graph) or len(edges) < graph.number_of_edges()))
