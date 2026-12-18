"""Question recommendation engine.

Decides *which questions to suggest next* from a user's progress, topic strengths and
weaknesses, and preferences.

Design intent:
    - Keep it as plain Python that receives data and returns ranked question ids,
      so it can be unit-tested without a database or HTTP server.
    - A service in `app/services/` loads the data, calls this package, stores the
      result in recommendation history and hands it to an API route.
    - It never imports FastAPI and knows nothing about the frontend.
"""
