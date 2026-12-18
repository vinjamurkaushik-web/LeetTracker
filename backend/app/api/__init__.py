"""HTTP layer: turns HTTP requests into service calls and service results into JSON.

Routes stay thin - validate input with schemas, call a service, return a schema.
Business logic belongs in `app/services/`, never here.
"""
