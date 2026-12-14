# AI Lessons Learned — Search Engine

This page captures what I learned while building, modernizing, and testing **search_engine** with AI coding tools.

## Key Takeaways

- Modernizing the Bottle + MongoDB stack with AI—including Waitress serving, `webtest` integration tests, and Dependabot updates—turned an experiment into a maintainable service.
- Testing both the HTML form path and the JSON API path ensured ranking and highlighting behavior stayed consistent across interfaces.
- Using `.env.example` for database configuration kept local setup simple without committing credentials.

## Workflow Notes

- I keep verification automated (unit tests, linters, or offline checks) so AI-assisted changes are validated objectively rather than by eye.
- I review security-sensitive paths—credentials, proxy headers, serialization, and file I/O—explicitly before publishing a repository.
