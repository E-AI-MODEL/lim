# Field trials of the interface checks

`eai-lim route`, `eai-lim observe` and `eai-lim crosscheck` compare steps that a person recorded in a public user interface with a contract written beforehand. They are experimental and separate from the release comparison. One operator ran every trial, so the results show feasibility, not an error rate.

| Trial | What was checked | What it caught | What it missed or left open |
|---|---|---|---|
| [External pilot](EXTERNAL_CONTROLS.md) | Change and restore a setting in Teachable Machine, Google Translate and Bing Translator | All six visible transitions | It accepted all three deliberately wrong intermediate values. The [route check](EXTERNAL_CONTROLS.md#verify-the-intended-route) caught them on replay. |
| [0.4 field trial](../research/field040/README.md) | Nine routes in three public tools | All six deliberate deviations, from operator checkpoints | One false alarm when every slider step counted as a choice. Three missed detours when an event was lost silently. |
| [0.5 field trial](../research/field050/README.md) | The same nine scenarios, with a receipt kept at capture | The raw slider false alarm disappeared | Three of nine routes stayed unresolved. Events lost before the first receipt still cause false alarms and missed detours. |
| [0.6 repeat](../research/field060-independent/README.md) | Nine new routes, each recorded through one action log and two display readings | All nine routes classified correctly. When one display lost a step, a complete second display corrected all six derived errors. | When every channel lost the same event, three false alarms and three missed detours remained. |

The 0.6 repeat is called independent because it was run separately from the first 0.6 protocol. It used one browser and one observer, so it is not a test by independent users.

## Check an event stream

Use `eai-lim observe` to check a delivered event stream against a receipt kept at capture. LIM separates movements from confirmed selections and reports `unknown` when evidence is incomplete. [Input format and example](../research/field050/README.md#use-the-observation-checker).

## Compare several recordings

`eai-lim crosscheck contract.json policy.json channels.json` compares an action log with one or more display readings of the same run. It needs a complete action log and at least one complete display reading that agrees with it. Missing or contradictory recordings give `unknown`. The policy names the recording paths. It does not prove that they are independent, or that no action went unrecorded. [Input contract and example](../research/field060-independent/README.md#example).
