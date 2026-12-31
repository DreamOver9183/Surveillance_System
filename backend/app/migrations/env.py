from alembic import context

from app.models import Base

# app.migrate 會傳入已開啟的連線；直接用 alembic 指令時則使用設定檔中的資料庫
connection = context.config.attributes.get("connection")


def run(conn) -> None:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if connection is not None:
    run(connection)
else:
    from app.database import engine

    with engine.begin() as conn:
        run(conn)
