Harden this Dockerfile for production. Keep behaviour identical.

Apply where relevant: multi-stage build; minimal or distroless runtime base; pin base image by version AND digest;
non-root USER with a numeric UID; no secrets in layers (use BuildKit --mount=type=secret); combine and clean package
installs; COPY only what is needed (+ suggest a .dockerignore); HEALTHCHECK if no orchestrator probe;
exec-form ENTRYPOINT; read-only-root-filesystem compatibility.

Output: (1) the new Dockerfile, (2) a .dockerignore, (3) a table of each change and why,
(4) anything that might break at runtime (file permissions, writable paths, ports < 1024 as non-root).

<dockerfile>
...
</dockerfile>
