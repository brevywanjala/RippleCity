# RippleCity ? two-minute judge narration

Read the paragraphs aloud. Bracketed directions are screen cues. Target: approximately 1 minute 45 seconds of speech, leaving time for actions.

[Open Start guided judge demo. Show the dependency chain.]

When a power supply fails, which city services could fail next?and which response would help?

RippleCity helps a city resilience planner explore that question. This is Rippleford, a fictional city. Its assets and dependencies are stored in Relate, an embedded graph database.

Follow this chain. Power supports a water pump, and that pump serves a hospital. Those relationships come from the loaded graph.

[Start the outage. Advance to a downstream consequence.]

Now we simulate an outage. The timeline shows what changes and why. Backup supplies and reserves can delay the consequences, so we can inspect how the incident develops over time.

These are synthetic model results, calculated in fifteen-minute steps.

[Investigate. Open the saved investigation.]

The investigator follows the graph, runs the simulator, and evaluates responses. Here is its evidence?and here is the investigation retrieved from persistent Relate storage.

[Test a response. Show the outcome table and switch map outcomes.]

Now we test a response against taking no action. Both runs use the same graph and initial outage. The table shows the current results, and the map lets us compare them at the same moment.

Disruption combines affected population units and how long they are affected. Overlapping service populations can be counted more than once, so this is a model measure.

[Verify. Open the stored plan and outcome.]

A separate verifier checks modeled constraints and reruns the plan. We can retrieve the actions and outcome from Relate and download the evidence. Acceptance is a model check, not proof of real-world safety.

RippleCity makes connected consequences and proposed responses inspectable, helping a planner understand the evidence behind a decision.
