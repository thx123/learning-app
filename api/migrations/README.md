# migrations/

[Alembic](https://alembic.sqlalchemy.org/) runs these in order, whenever the API starts. After a change to `models.py`, in `api/`:

```bash
uv run alembic revision --autogenerate -m "What changed"
```

Read the new file before you keep it. A test fails when the migrations and `models.py` disagree.
