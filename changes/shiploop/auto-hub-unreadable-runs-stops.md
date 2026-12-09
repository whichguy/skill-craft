---
bump: patch
---
An automatically started progress hub that can no longer read its runs (for example because the ShipLoop copy it was started from was deleted) now stops after its idle timeout instead of running forever and pushing later hubs off the default port. A hub you started yourself is unchanged, and the next `next` or `resume` still starts a fresh hub when one is needed.
