# Architecture

```mermaid
flowchart LR
    Browser[Jinja2 / Bootstrap / Fetch] --> API[FastAPI routes and schemas]
    API --> Services[Roster / impact / backup / export services]
    Services --> Solver[OR-Tools CP-SAT]
    Services --> Validator[Independent Python validator]
    Services --> ORM[SQLAlchemy 2]
    ORM --> DB[(PostgreSQL)]
    API --> Facts[Read-only validated roster context]
    Facts --> Groq[Optional Groq explanations]
```

One modular monolith, one web process, one relational database. No external queue or agent system. Generation is bounded and serialized; configuration changes acquire a database coordination row lock. Publish always revalidates. APIs return factual conflicts; the LLM has no write tools or SQL access. Production uses signed manager sessions, CSRF, allowed hosts and request limits.
