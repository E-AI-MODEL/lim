# Field trials of the interface checks

`eai-lim route` and `eai-lim observe` compare steps that a person recorded in a public user interface with a contract written beforehand. They are experimental and separate from the release comparison. One operator ran every trial, so the results show feasibility, not an error rate.

| Trial | What was checked | What it caught | What it missed or left open |
|---|---|---|---|
| [External pilot](EXTERNAL_CONTROLS.md) | Change and restore a setting in Teachable Machine, Google Translate and Bing Translator | All six visible transitions | It accepted all three deliberately wrong intermediate values. The [route check](EXTERNAL_CONTROLS.md#verify-the-intended-route) caught them on replay. |
| [0.4 field trial](../research/field040/README.md) | Nine routes in three public tools | All six deliberate deviations, from operator checkpoints | One false alarm when every slider step counted as a choice. Three missed detours when an event was lost silently. |
| [0.5 field trial](../research/field050/README.md) | The same nine scenarios, with a receipt kept at capture | The raw slider false alarm disappeared | Three of nine routes stayed unresolved. Events lost before the first receipt still cause false alarms and missed detours. |

## Check an event stream

Use `eai-lim observe` to check a delivered event stream against a receipt kept at capture. LIM separates movements from confirmed selections and reports `unknown` when evidence is incomplete. [Input format and example](../research/field050/README.md#use-the-observation-checker).
