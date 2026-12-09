# Engineering context

- Prefer verified APIs and minimal changes over speculative scaffolding.
- Use repository-specific instructions, existing tooling, and native platform commands.
- Separate architecture, implementation, review and testing. Delegate only when useful.
- Keep secrets out of prompts, logs and version control. External mutations need approval.
- Use reproducible commands, record errors, and report tests actually executed.
- For Windows, do not assume WSL, Docker, CUDA support or POSIX paths.
