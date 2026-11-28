"""Read-only account graph routes, sharing Phase 2A's reference dependency."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import Field

from ..schemas import knowledge_graph as g
from ..schemas.account_intelligence import ErrorResponse
from ..services import graph_service
from .account_intelligence import Context

def validate_query(request: Request):
    allowed = {"as_of"}
    if request.url.path.endswith(("/graph", "/neighbors")):
        allowed.update({"depth", "max_nodes", "max_edges", "node_types", "relationship_types",
                        "relationship_natures", "confidence_states", "lifecycle_states",
                        "freshness_states", "min_confidence", "eligible"})
    if set(request.query_params) - allowed:
        raise HTTPException(422, "Unsupported graph query parameter")


router = APIRouter(prefix="/companies/{company_id}/graph", tags=["Knowledge Graph"], dependencies=[Depends(validate_query)], responses={
    404: {"model": ErrorResponse, "description": "Company or graph item not found in account context"},
    422: {"model": g.GraphValidationError, "description": "Invalid query/identifier, unsupported filter or incompatible expansion limits"},
    503: {"model": ErrorResponse, "description": "Database unavailable or scoped projection budget exceeded"},
})
FilterValue = Annotated[str, Field(min_length=1, max_length=80)]
ItemID = Annotated[str, Path(min_length=1, max_length=80)]


def options(
    depth: Annotated[int, Query(ge=1, le=3)] = 1,
    max_nodes: Annotated[int, Query(ge=1, le=200)] = 60,
    max_edges: Annotated[int, Query(ge=1, le=400)] = 120,
    node_types: Annotated[list[g.EntityKind] | None, Query(max_length=12)] = None,
    relationship_types: Annotated[list[FilterValue] | None, Query(max_length=20)] = None,
    relationship_natures: Annotated[list[g.Nature] | None, Query(max_length=3)] = None,
    confidence_states: Annotated[list[g.ConfidenceState] | None, Query(max_length=4)] = None,
    lifecycle_states: Annotated[list[FilterValue] | None, Query(max_length=20)] = None,
    freshness_states: Annotated[list[FilterValue] | None, Query(max_length=10)] = None,
    min_confidence: Annotated[float | None, Query(ge=0, le=1, allow_inf_nan=False)] = None,
    eligible: bool | None = None,
):
    return dict(depth=depth, max_nodes=max_nodes, max_edges=max_edges,
                filters=g.AppliedFilters(node_types=sorted(set(node_types or [])),
                    relationship_types=sorted(set(relationship_types or [])),
                    relationship_natures=sorted(set(relationship_natures or [])),
                    confidence_states=sorted(set(confidence_states or [])),
                    lifecycle_states=sorted(set(lifecycle_states or [])),
                    freshness_states=sorted(set(freshness_states or [])),
                    min_confidence=min_confidence, eligible=eligible))


Options = Annotated[dict, Depends(options)]


@router.get("", response_model=g.GraphResponse, summary="Read a bounded account graph without materialization")
def graph(context: Context, query: Options):
    return graph_service.neighborhood(context, **query)


@router.get("/metadata", response_model=g.MetadataResponse, summary="Read semantic legend and filter applicability")
def metadata(context: Context):
    return graph_service.graph_metadata(context)


@router.get("/nodes/{node_id}/neighbors", response_model=g.GraphResponse, summary="Expand a permitted node within the same account scope")
def neighbors(context: Context, node_id: ItemID, query: Options):
    return graph_service.neighborhood(context, center=node_id, **query)


@router.get("/nodes/{node_id}", response_model=g.NodeResponse, summary="Read typed, privacy-filtered graph node details")
def node(context: Context, node_id: ItemID):
    return graph_service.node(context, node_id)


@router.get("/edges/{edge_id}", response_model=g.EdgeResponse, summary="Read a scoped relationship and its provenance")
def edge(context: Context, edge_id: ItemID):
    return graph_service.edge(context, edge_id)
