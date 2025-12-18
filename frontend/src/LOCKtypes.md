LOCKtypes

LockBot can offer a few “lock types” that mix penalties, rewards, and an AI coach, all while keeping final control with the user.

1. Core lock model
Lock scope

User chooses:

Income lock: percentage or fixed amount of each payday.

Balance lock: fixed amount locked until a target date.

Lock state

active (funds locked and used for scheduled bills).

break_requested (user has asked to unlock).

broken (lock ended early).

completed (lock ended on time with all bills paid).

Data you store per lock

User ID, source account, bills account, optional long‑term savings account.

Lock amount/percentage, start date, end date, penalty config, reward config, AI‑review required flag.

2. Penalty‑to‑savings lock
User options when creating this lock

“If I break this lock early, move X% (e.g. 10–50%) of the unlocked amount into my long‑term savings account, which is locked until [date/months].”

X% and long‑term lock duration are configurable but within your min/max bounds.

Behaviour

When a user breaks:

Compute penalty_amount = unlocked_amount * penalty_rate.

Initiate two transfers:

penalty_amount → long‑term savings account (no early access).

Remainder → user’s chosen spending account.

Mark lock as broken, and mark the savings lock as active until its own maturity.

UX

Clear copy: “You’re choosing a self‑imposed consequence to protect yourself from impulses, not a fee for us.”

Always show the projected penalty if they try to break early.

3. Reward‑focused lock
User options

Choose a “discipline streak” goal (e.g. 3, 6, 12 months with no breaks and all bills paid).

Choose reward type (you can implement gradually):

Cash reward (small percentage cashback funded by you).

Boosted interest rate on a savings pot for a set period.

Fee discounts or feature unlocks in the app.

Behaviour

Track streak_months for each lock.

When a lock reaches its scheduled end and all bills were covered without any early break:

Trigger reward logic (credit bonus, apply interest boost, etc.).

Mark lock as completed_with_reward.

If the user breaks early:

Mark as broken_no_reward and display what was forfeited.

UX

Show progress bars (“2 of 6 months complete”), upcoming reward, and what is lost if they break now.

4. AI‑assisted unlock flow
When a user taps “Unlock early” on a lock with AI review:

Change state to break_requested.

Open a chat‑style screen with the AI coach.

AI inputs

User’s explanation (free text/voice).

Upcoming bills and due dates.

Current locked balance, main balance, and any emergency buffer rules.​

AI outputs

Classification: emergency vs non_essential vs ambiguous.

Recommendation: strongly_discourage, discourage, or approve.

Concrete suggestions: alternative cuts, partial unlock amount, or keeping the lock.

Decision logic

If emergency or user insists after warnings:

Proceed with unlock but:

Apply the penalty‑to‑savings if configured, or

Mark the streak as broken and show lost rewards.

If non_essential and user accepts advice:

Cancel unlock, keep lock active, possibly give a small “discipline boost” (badge or micro‑reward).

UX

Always make it clear the AI is advising, not unilaterally blocking; user can still confirm unlock after reading the advice.

5. Compliance and safety rails
Explicit opt‑in

Each lock type has a short, plain‑language explanation and a checkbox: “I understand this is a self‑chosen rule and I can still access my money, but it may cost me rewards or move some funds into longer‑term savings.”​

Caps and safeguards

Maximum penalty percentage (e.g. 50%).

No penalty on clearly small or emergency unlocks under a threshold.

Clear disclosure that you do not provide regulated credit or investment advice; the AI is a coach, not a financial adviser.​

If you want to hand this to code agents, next step can be a JSON‑style schema for the locks table and a list of API endpoints (create lock, break lock, AI‑unlock session, apply penalty, complete lock) matching this spec.

