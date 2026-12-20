---
name: Minimal counterexample
about: Share one synthetic retry failure or a scenario that should pass.
title: "[Case] "
---

Please use invented IDs and data. Leave out real messages, credentials and customer details.

**What did the user ask for?**

**Which tool behavior matters?**
Does the service deduplicate keys? Can reads lag? When is the timeout injected?

**What did the agent see?**
Give a short sequence of calls and observed results.

**What actually happened?**
List expected and observed delivery counts for each independent request.

**How can we reproduce it?**
Include a minimal offline handler or command. What happens without faults?
