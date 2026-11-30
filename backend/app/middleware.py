"""Limit cross-origin POST access to evaluation and explicit public collection routes."""
from fastapi.middleware.cors import CORSMiddleware


class PathfinderCors:
    def __init__(self,app,allow_origins):
        common={'allow_origins':allow_origins,'allow_headers':['*']}
        self.readonly=CORSMiddleware(app,allow_methods=['GET'],**common)
        self.evaluation=CORSMiddleware(app,allow_methods=['POST'],**common)

    async def __call__(self,scope,receive,send):
        write_paths = {'/api/pathfinder/evaluate', '/api/collection/preview', '/api/collection/import'}
        middleware=self.evaluation if scope.get('path') in write_paths else self.readonly
        await middleware(scope,receive,send)
