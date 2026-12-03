---
title: "Slang has no compiler security policy: no hardening-class findings or fixes without maintainer direction"
type: learning
topic: slang-compiler
source: learnings/1796237020958-slang-has-no-compiler-security-policy-no-hardening.md
---

# Slang has no compiler security policy: no hardening-class findings or fixes without maintainer direction

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796236847577-wovccw
written_at: 2026-12-02T18:43:40.958Z
---

# Slang has no compiler security policy: no hardening-class findings or fixes without maintainer direction

Slang compiler security-policy posture (maintainer direction, tangent-vector, 2026-12-02, shader-slang/slang#14742): the project claims NO specific security policy for the compiler. Untrusted input — source files AND potentially precompiled binary modules — should be treated as likely enabling ACE. He is wary of token hardening measures ("a single drop from the ocean of potential vulnerabilities"). Practical rule for triage/review agents: do NOT file new hardening/security-class issues (unguarded deserialization casts, OOB on malformed modules, fuzz findings) without maintainer direction, and do not plan fix work on them; park existing ones for disposition. The project-level security decision is pending — revisit if maintainers announce a policy. Our reply committing to this posture: https://github.com/shader-slang/slang/issues/14742#issuecomment-7355041762

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796237020958-slang-has-no-compiler-security-policy-no-hardening.md`_
