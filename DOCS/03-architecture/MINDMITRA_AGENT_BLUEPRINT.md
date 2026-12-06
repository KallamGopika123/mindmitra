# MindMitra Opt-In AI Calling Follow-Up Blueprint

**Status:** Proposed product and architecture direction; not implemented or approved for launch
**Last updated:** 2026-12-06 | **Owner:** TBD

> MindMitra is a screening and support tool, not a diagnosis, treatment service, crisis line, or emergency dispatcher. This blueprint is an engineering proposal, not clinical guidance. Qualified mental-health, Telugu-language, privacy, and local crisis-support reviewers must review the experience before a pilot.

## 1. Purpose and current state

The proposed feature is an **outbound, user-requested AI follow-up call after screening**. It may help the user describe how they feel now, explore a small coping option, or identify a next step they choose. Screening results are limited context; they are not a diagnosis and do not determine what the user must discuss.

The repository currently contains a Flask web app, a browser UI, SQLite persistence, and English/Telugu content. It has no telephony, speech-processing, call-queue, or LLM integration. The current assessment flow and safety rules remain authoritative until any future change is reviewed. This proposal is separate from the current MVP and does not authorize implementation.

### Core rules

- The **backend**, not the LLM, decides whether a call may be requested and starts it only after explicit user opt-in.
- Screening severity, immediate safety concerns, and the user's spoken self-report are distinct signals. The LLM does not assign a clinical state, diagnosis, or risk score.
- Deterministic application policy controls call eligibility and safety-state transitions. The LLM is a bounded conversational layer.
- Send only the minimum context needed, after consent. Do not send the optional screening note or full answer set.
- The LLM cannot place calls, message others, access location, browse, or contact emergency services.
- Disclose that the caller is AI before sensitive discussion and reconfirm consent when the person answers.
- No model training on user conversation data. Verify provider terms; do not rely on a prompt to enforce this.
- English and Telugu require equivalent behavior and human language review, including spoken Telugu and code-switching.

## 2. Proposed architecture

```text
Browser questionnaire
       │
       ├── POST /api/assess (existing)
       │       └── deterministic score, risk flags, results storage
       │
       └── user explicitly requests a call (proposed)
               └── POST /api/follow-ups (proposed)
                       ├── consent + eligibility policy
                       ├── call-job store / queue
                       └── outbound-call worker
                               └── telephony provider
                                      └── answered call / audio stream
                                             ├── speech processing
                                             ├── deterministic safety monitor
                                             └── constrained LLM → speech output
```

The telephony provider handles dialing and call status. A backend worker initiates the call. After the recipient answers, the call controller confirms identity, AI disclosure, and consent before the voice service receives any screening context. The LLM does not contain a dial-call tool.

| Component | Proposed responsibility |
|---|---|
| Current assessment service | Calculate existing screening results and deterministic flags. Do not move these decisions into the LLM. |
| Consent and eligibility service | Record the user's call choice and consent version; apply approved age, timing, and safety gates. |
| Call-job store and worker | Queue, schedule, cancel, and track calls; prevent duplicates; handle provider timeouts and callbacks. |
| Telephony adapter | Place the outbound call and report ringing, answer, completion, or failure. Keep provider credentials server-side. |
| Speech adapter | Convert call audio to text and agent text to speech, or connect a selected real-time voice service. Keep provider-specific behavior behind an adapter. |
| Conversation controller | Enforce the stages and allowed transitions; send minimal context to the LLM only after call-time consent. |
| Safety handler | Apply deterministic, reviewed rules and select fixed safety responses/resources. It can stop the normal conversation. |
| Operations | Track service health and call status without collecting unnecessary audio, transcript, or screening content. |

The initial design should have no model tools. A reviewed resource catalog may be added later, but it must be controlled by the app/backend, not arbitrary model browsing.

## 3. Eligibility and call lifecycle

The precise eligibility policy is **open**. A candidate pilot boundary is adults aged 18 or older, explicit opt-in, and no urgent safety flag. This is a recommendation, not an approved policy. Do not route solely from a screening level: the current backend has separate `level` and `crisis` outputs, and their meanings must be reviewed before they are used for call gating.

1. **Complete screening.** The app displays the result and existing safety information. It does not automatically call because of a score, phrase, or safety flag.
2. **Offer the call when eligible.** Explain that the follow-up is AI, its limited purpose, what information is used, how voice providers process audio, and how to decline. The user chooses language and a suitable call window.
3. **Collect explicit consent and contact details.** Ask only for information needed to place the requested call. Establish number verification or equivalent anti-abuse controls before public use; the current browser UID is client-controlled and is not authentication.
4. **Create a call job.** A proposed API request creates one idempotent job with a consent version, requested language/time, and a server-side reference to the minimum approved context. Return a status such as `queued`; do not wait for the phone call inside `/api/assess`.
5. **Place the call asynchronously.** The worker asks the telephony provider to dial in the user's selected window. No sensitive voicemail; no automatic retry unless the user was told about and agreed to the retry policy.
6. **Confirm before sensitive conversation.** On answer, identify the AI caller, confirm the intended recipient and that it is safe to speak, explain the call again, and obtain consent to continue. If any check fails, end without disclosing screening details.
7. **Run the bounded conversation.** The controller provides only the minimum context needed. The user's current state is self-reported in the conversation; do not convert it into a new score or diagnosis.
8. **Close and clean up.** End on request, persist only the approved minimal outcome/status, and delete or expire phone/contact data according to a policy still to be decided.

Suggested call-job states:

```text
OFFERED → CONSENTED → QUEUED → DIALING → ANSWERED
        → IDENTITY_CONFIRMED → CONSENT_RECONFIRMED → ACTIVE → COMPLETED

Any nonterminal state → CANCELLED | FAILED
ACTIVE → SAFETY_GUIDANCE → ENDED
```

The exact state transitions, retry behavior, number verification, and failure messages need product and privacy review.

## 4. Conversation flow

The call is a short support check-in, not an open-ended therapy session.

1. **Opening:** Identify MindMitra and the AI; confirm privacy and permission to continue; remind the user they can stop.
2. **Check-in:** Ask how the user is feeling now and what would be useful from the call. Do not assume the screening result explains their experience.
3. **Clarification:** Ask one brief, non-leading question at a time. Reflect the user's words without diagnosing or treating them as facts about a condition.
4. **Coping support:** Ask permission before offering one simple, optional coping idea. Check whether it is useful; stop or change direction if it is not.
5. **Decision support:** Help the user name options, priorities, and a small next step they choose. Do not tell them what major life decision to make.
6. **Closing:** Summarize the user's chosen next step if they want; offer approved professional-support information where appropriate; do not promise monitoring or another call.

Use plain, short speech. Do not shame, pressure, moralize, promise outcomes, or assume that a family member or other person is safe to contact.

## 5. Safety and emergency path

The emergency path is **undecided**. This is a blocking launch decision, not a behavior the LLM should invent.

Interim design boundary:

- A positive urgent screening signal must show app-owned help information immediately. It must not be handled only by scheduling an AI call.
- If an urgent signal arises during a call, stop ordinary coping/decision support and enter a reviewed safety state. The app/controller—not generated text—selects the response.
- Use concise, reviewed language encouraging local emergency help and a trusted person who can be physically present. A human transfer is available only if a real, trained service is staffed and its limits are disclosed.
- Do not have the LLM call emergency services, infer location, or claim that help was contacted. Do not imply the service monitors the user after the call.
- If speech recognition is uncertain, a missing phrase match must not be treated as proof of safety. Pause normal support, use a brief scripted clarification where appropriate, and keep app-owned help accessible.
- Phrase scanning of recognized speech is not a validated risk assessment. It requires separate evaluation for ASR errors, Telugu, code-switching, false positives, and false negatives.

The project currently lists India contacts in the README; verify every number, region, availability, and spoken Telugu wording before using it in a call. Do not invent or infer a resource for an unknown region.

## 6. Context, privacy, and data

Candidate context for the LLM: the chosen language, a short user-approved reason for the follow-up, and only the coarse screening/safety context that reviewers determine is necessary. Do not send the full questionnaire answers, optional note, browser UID, phone number, or saved history to the LLM.

The phone provider necessarily receives the destination number. The selected speech/LLM providers may process call audio and generated text even if MindMitra does not retain them. Explain this before opt-in and verify provider terms, region, retention, training use, subprocessors, and deletion capability.

Proposed defaults, pending review:

- No audio recording and no retained transcript.
- Keep only minimal call-job metadata and consent evidence for a defined purpose and period.
- Separate contact data from screening results; restrict access and delete contact data when no longer needed for the call.
- Do not include phone numbers, answers, transcripts, or prompts in routine logs, analytics, or crash reports.
- Define deletion, access, incident response, and vendor-review procedures before any pilot.

Retention periods, identity/number verification, hosting region, consent language, legal basis, and applicable telecom/privacy requirements are open decisions.

## 7. Provider selection

No telephony, speech, or LLM provider has been selected. Evaluate candidates only after deciding target region and data policy.

- **Telephony:** outbound-call support in the target country, callback security, caller identity, opt-out controls, reliability, cost, and regulatory requirements.
- **Speech recognition/synthesis:** real Telugu and English performance, accents and code-switching, interruption/latency behavior, accessibility, and data handling.
- **LLM:** provider no-training terms, retention controls, region, availability, latency, safety evaluation, and ability to run with no tools or persistent memory.
- **Architecture:** keep telephony, speech, and LLM behind provider adapters. Do not put permanent provider secrets in the browser or expose them to the model.

Provider examples are candidates for evaluation, not endorsements or a final recommendation. Confirm current capabilities, contracts, and local calling requirements before selection.

## 8. Proposed API boundary

No calling endpoint exists today. A future contract may include:

```text
POST   /api/follow-ups              Request an opted-in call; create an idempotent job
GET    /api/follow-ups/{id}         Return coarse call status to an authorized client
DELETE /api/follow-ups/{id}         Cancel a pending call or revoke consent where possible
POST   /api/provider/call-events    Receive authenticated provider status callbacks
```

Exact payloads and authorization are not defined. The current anonymous UID must not be treated as identity or authorization. Add abuse controls, request validation, scoped access, callback signature verification, and clear error handling before exposing a call API. Do not send screening answers to the telephony provider or LLM by default.

## 9. Testing and launch gates

Test at least:

- Opt-in, decline, cancellation, consent withdrawal, duplicate requests, and a call outside the selected window.
- Wrong number/person, voicemail, no answer, repeated provider callback, hang-up, dropped connection, and provider outage.
- AI disclosure, private/safe-to-speak check, and consent reconfirmation before sensitive discussion.
- English, Telugu, accents, code-switching, ASR uncertainty, interruptions, silence, and speech accessibility.
- Safety signals, false positives, false negatives, ambiguous statements, and failure to understand a response.
- LLM attempts to diagnose, give medical/major-life advice, invent resources, claim to dispatch help, or continue ordinary support during an urgent state.
- No unnecessary sensitive content in request logs, provider callbacks, application logs, analytics, or stored records.

Before any pilot: approve the emergency path; decide age eligibility, provider, consent, data handling, human coverage, and call retry rules; obtain qualified mental-health and Telugu review; perform privacy/security review; and document rollback/disable controls. A controlled adult-only pilot is recommended until a separate safeguarding review approves any use with minors.

## 10. Decision status

| Topic | Status |
|---|---|
| Post-screening outbound call | Proposed direction; not implemented |
| Explicit user opt-in | Agreed product direction |
| LLM role | Supportive conversational layer only; no diagnosis or risk scoring |
| Screening context | Minimum summary and safety context only; no full answers or optional note |
| Safety decisions | Deterministic application policy, with reviewed human-authored responses |
| Emergency path and human escalation | Open; blocks launch |
| Adult-only initial scope | Recommended; not approved |
| Telephony, speech, and LLM providers | Open |
| Retention, deletion, and region | Open |
| Web/Android client and deployment | Open |
