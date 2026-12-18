"""Pydantic schemas: the shapes of JSON request bodies and responses.

These form the public API contract used by the frontend and extension. They are
deliberately separate from `app/models/` so the database can change without
breaking API clients (and vice versa).
"""
