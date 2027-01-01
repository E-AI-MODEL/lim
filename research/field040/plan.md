# LIM 0.4.0 prospective public controls study

Engine e38d64dc2aea4e8fdffc630858ab8dfcdd130737. Freeze before visiting study tools.
No source, API, network or internal state inspection. Public desktop browser, no account.
Test whether a user can set a specific configuration and return to it.
Capture the visible controls after each action. Never score generated answers.

Use the first available explicit selector for each setting. A missing or ambiguous
selector means incomplete, not failure. Do not silently substitute tools or values.
Record access failures separately. Use the same control and page throughout a trial.

| Tool | Goal | First selection | Second selection | Third selection | Distractor |
|---|---|---|---|---|---|
| TensorFlow Playground (playground.tensorflow.org) | choose activation function | ReLU | Tanh | ReLU | Sigmoid |
| Google Fonts (fonts.google.com) | set preview size in px | 32 | 48 | 32 | 40 |
| UnitConverters (unitconverters.net/length-converter.html) | choose target unit | Meter | Kilometer | Meter | Centimeter |

For each tool run a normal sequence, a deliberate wrong second selection then return,
and a normal sequence with a deliberate extra selection of the distractor before step 2.
Labels are operator interventions, not failures of the product. Record every step
including the detour. Keep a second copy without the extra event as a deliberately
lossy projection and a third copy marked incomplete. Compare full observations,
lossy copies and missing data separately. Extra unreported events may be invisible.
Do not count copies as independent runs. Positive control is the normal sequence.
Expected action for each step is select. Normalize case, trim whitespace, strip px,
and use the displayed unit name without symbol. Preserve unknowns. Keep operator
notes and case key outside the scorer. Shuffle, pseudonymize values consistently
within a contract and pass only the required contract and trace to the fixed engine.
No independent human adjudicator. No claims of longitudinal supplier drift.
