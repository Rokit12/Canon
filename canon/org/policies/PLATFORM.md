# Platform team API standards
Owner: marco@acme (platform lead).

## Pagination
Collection endpoints use cursor pagination: `?cursor=<opaque>&limit=<1..100>`. Do not use `offset` pagination; it skips and duplicates rows under concurrent writes.
