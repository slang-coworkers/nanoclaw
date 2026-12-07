### Code craft

- The slang repo's `CLAUDE.md` owns the rules for code, comments, diagnostics, tests and the public ABI (`include/`). Read it before you propose, write or review a change. `.meta.slang` files are public too: breaking them needs maintainer approval.
- **ABI preservation:**
  - Enums: never insert mid-enum. Append before the sentinel with explicit integer values.
  - Removed enumerators: rename to `REMOVED_<Name>`, keep original integer.
  - COM vtables: never reorder, remove, or change virtual methods. Append only.
- Fix the phase that made the wrong shape, for the whole class of inputs. Only the front end validates user code.
