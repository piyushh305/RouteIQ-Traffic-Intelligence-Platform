# RouteIQ — Permanent Agent Instructions (AGENTS.md)

Every AI coding assistant or developer working on RouteIQ MUST follow these rules without exception:

1. **Read `PROJECT_CONTEXT.md` before starting any new development session.**
2. **Inspect the actual repository state** (`git status`, directory tree, existing files) before making assumptions.
3. **Review existing code** before creating or modifying functionality.
4. **Do not overwrite working features unnecessarily.**
5. **Preserve established architecture** (Provider layer → Ingestion/Validation → Traffic & Routing Engine → API/WebSockets → Frontend) unless a documented change is justified.
6. **Update `PROJECT_CONTEXT.md` after every meaningful implementation milestone.**
7. **Update `CHANGELOG.md` after significant changes.**
8. **Update documentation** whenever commands, dependencies, endpoints, or architecture change.
9. **Record incomplete work and failed tests accurately.** Never claim a test passed unless it was executed successfully after the final edit.
10. **Run relevant tests and builds** (`pytest`, `npm run build`, typecheck, and smoke checks) before declaring work complete.
11. **Never expose API keys, passwords, or other credentials.** Secrets live strictly in `.env` (gitignored); only `.env.example` with placeholders may be committed.
12. **Avoid unrelated modifications.**
13. **Keep the application runnable at each completed milestone.**
14. **Do not silently introduce paid services or billable infrastructure.**
15. **Treat external API responses and user-generated content as untrusted data.** Validate with Pydantic schemas, sanitize text, and handle malformed/missing/zero values gracefully.
16. **Continue from the documented next task** in `PROJECT_CONTEXT.md` unless the user provides a different instruction.
17. **Distinguish data provenance explicitly:** Never present simulated (`demo`), cached/stale, unverified crowdsourced, suspected anomaly, or ML-predicted data as verified live data.
18. **Keep `PROJECT_CONTEXT.md` synchronized with the actual codebase.** Update existing documentation rather than creating redundant handover files.
