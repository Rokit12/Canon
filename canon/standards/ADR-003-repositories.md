# ADR-003: Database access goes through repositories
Status: accepted
Decision: route handlers never run SQL. All database access goes through a repository class in `app/repositories/` (for example `OrderRepository.get(order_id)`). Raw `execute("SELECT ...")` in a route is a violation.
Check: no `.execute(` with SQL text in files under `app/routes/`.
