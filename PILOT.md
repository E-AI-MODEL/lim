# Offline observation checks

Python 3.11+, standard library. Run python3 -m unittest. Compare trusted exports with python3 lim.py trace old.json new.json. Only compare matching deployments, scenarios, roles, task identities and mission stages with the same collector. The caller must enforce this. This research prototype does not authenticate inputs.

Plan compares task kinds, effects and dependencies. Workers are the distinct observed worker/version/adapter tuples per task. Route changes include retries. Distinct tuples can reflect routing, not necessarily deployment changes. Missing inputSource is unknown. This optional extension needs a trusted source category or upstream task reference, never raw input. A complete event count cannot establish coverage of unlogged operations. Same means equal projected fields only. No alignment or persistent drift verdict is inferred.

## External document check

Run python3 lim.py copilot before.md after.md guide.md with github/docs:
- 5f69fed314ec458c63ed27a1ff087896da99e54b content/copilot/responsible-use/copilot-cloud-agent.md
- c8ff1849a51e60b7f6503e9046f550715008ff30 content/copilot/responsible-use/agents.md
- c8ff1849a51e60b7f6503e9046f550715008ff30 content/copilot/how-tos/copilot-on-github/use-copilot-agents/research-plan-iterate.md

Observed wording match: true, false, true. This is a fixed line match only. Negation, rephrasing and line breaks require review. No runtime access or assertion about a product setting.
