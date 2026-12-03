## This install

These lines override the general base context where the two differ:

- **Forge: GitLab only.** The projects live on the install's Khronos GitLab. There is no GitHub here: wherever the base context mentions GitHub, PRs or `gh`, read GitLab and MRs. Never use `gh`.
- **One peer.** Packages come only from `khrbotnv`, and results go only to `khrbotnv`. There is no other coworker chain, thread or channel.
- **The gateway decides.** It allows only pushes, MR and note requests for the manifest's projects. Anything else is blocked, and a block is final.
