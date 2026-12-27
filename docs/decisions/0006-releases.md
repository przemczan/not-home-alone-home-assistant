# 0006: A new version in the manifest makes the release

Agreed on 2026-12-26.

**Decision.** A GitHub workflow makes a release when the manifest's version changes
on `main` ([how](../checks-and-releases.md#making-a-release)).

**Conditions**

- It runs only after the checks passed on that commit, and may write releases only.
- The tag equals the version. An existing release is left alone.
- Versions stay 0.x until the try-out with a real Home Assistant has passed. 1.0.0
  is [a change of its own](/tasks/3deeea5e-525b-42e8-a633-7dfc1aa34a96) after it.

**Reasons.** The version is written in one place and reviewed like any change. The
Marketplace needs a
[published release](../research/home-assistant.md#the-marketplace), not only a tag.

**Rejected**

- *A tag pushed by hand:* tag and manifest can differ, and The Office publishes
  only by merging.
- *A release for each merge:* families would get an update for a corrected doc.
- *A ZIP on the release:* nothing is built, so it would only be one more thing to
  go wrong.
