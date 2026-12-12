from aiogram import Router

from . import character, gm, help, rolls


def build_router() -> Router:
    router = Router()
    router.include_router(help.router)
    router.include_router(character.router)
    router.include_router(rolls.router)
    router.include_router(gm.router)
    return router
