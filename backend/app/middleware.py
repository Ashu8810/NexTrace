"""Preserve GET-only cross-origin access except the computational evaluation route."""
from fastapi.middleware.cors import CORSMiddleware


class PathfinderCors:
    def __init__(self,app,allow_origins):
        common={'allow_origins':allow_origins,'allow_headers':['*']}
        self.readonly=CORSMiddleware(app,allow_methods=['GET'],**common)
        self.evaluation=CORSMiddleware(app,allow_methods=['POST'],**common)

    async def __call__(self,scope,receive,send):
        middleware=self.evaluation if scope.get('path')=='/api/pathfinder/evaluate' else self.readonly
        await middleware(scope,receive,send)
