------------------------------ MODULE pipeline ------------------------------
(* To check: sh scripts/tla-check.sh (runs pipeline.cfg for docx-reverse-pandoc and pipeline-pdf.cfg for pdf-reverse-pandoc).
   Covers: skills/docx-reverse-pandoc/scripts/run.py, which is the same file in pdf-reverse-pandoc. Each skill names its required gates in
   gates-required.json (the model's AllGates), and the docx skill's report phase also needs report.html (the model's html).
   One action per run.py command, with only the guards that command has. *)
EXTENDS Naturals, Sequences

CONSTANTS N, MaxRounds, Budget, AllGates
VARIABLES state, rounds, agents, gates, open, status, fm, fd, html
vars == <<state, rounds, agents, gates, open, status, fm, fd, html>>

PhaseState == {"pending", "done", "skipped"}

Init == /\ state = [p \in 1..N |-> "pending"]
        /\ rounds = 0 /\ agents = 0 /\ gates = {} /\ open = 0 /\ status = "in_progress"
        /\ fm = FALSE /\ fd = FALSE /\ html = FALSE

(* Any command that changes the run reopens a complete one, and a closed run's report.html describes only that closed run, so reopening removes it (drop_html). *)
Reopened == /\ status' = IF status = "complete" THEN "in_progress" ELSE status
            /\ html' = IF status = "complete" THEN FALSE ELSE html

Prefix(p) == \A q \in 1..(p-1) : state[q] \in {"done", "skipped"}
Ordered == \A p \in 1..N : state[p] = "done" => Prefix(p)

(* phase: any state, no order check, reopens. A done fix phase adds a round; bounded here to keep the space finite. *)
Phase(p, s) == /\ state' = [state EXCEPT ![p] = s] /\ Reopened /\ UNCHANGED <<rounds, agents, gates, open, fm, fd>>
Fix == /\ rounds <= MaxRounds /\ rounds' = rounds + 1 /\ Reopened /\ UNCHANGED <<state, agents, gates, open, fm, fd>>

(* agents: any number, reopens. *)
Agents(n) == /\ agents' = n /\ Reopened /\ UNCHANGED <<state, rounds, gates, open, fm, fd>>

(* gates: replaces every recorded gate and notes whether the fonts gate said missing; reopens. gates holds the ones that did not fail. *)
Gates(g, m) == /\ gates' = g /\ fm' = m /\ Reopened /\ UNCHANGED <<state, rounds, agents, open, fd>>

(* font: records the user's choice about missing fonts; reopens. *)
Font == /\ fd' = TRUE /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates, open, fm>>

(* finding add: reopens. finding resolve: any state, including open again, reopens. *)
Open == /\ open < 2 /\ open' = open + 1 /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates, fm, fd>>
Resolve == /\ open > 0 /\ open' = open - 1 /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates, fm, fd>>
Reopen == /\ open < 2 /\ open' = open + 1 /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates, fm, fd>>

(* stop: ends the run as incomplete and removes report.html. *)
Stop == /\ status' = "incomplete" /\ html' = FALSE /\ UNCHANGED <<state, rounds, agents, gates, open, fm, fd>>

(* report with validate: checks phases before report, every required gate, no open finding, and that missing fonts have a decision; marks report done and completes. *)
Complete == /\ \A p \in 1..(N-1) : state[p] \in {"done", "skipped"}
            /\ rounds <= MaxRounds /\ agents <= Budget /\ gates = AllGates /\ open = 0
            /\ (fm => fd)
            /\ state' = [state EXCEPT ![N] = "done"] /\ status' = "complete"
            /\ UNCHANGED <<rounds, agents, gates, open, fm, fd, html>>

(* report_html.py: writes report.html, and refuses unless the run is complete. *)
Html == /\ status = "complete" /\ html' = TRUE /\ UNCHANGED <<state, rounds, agents, gates, open, status, fm, fd>>

Next == \/ \E p \in 1..N, s \in PhaseState : Phase(p, s)
        \/ \E n \in 0..(Budget + 1) : Agents(n)
        \/ \E g \in SUBSET AllGates, m \in BOOLEAN : Gates(g, m)
        \/ Fix \/ Font \/ Open \/ Resolve \/ Reopen \/ Stop \/ Complete \/ Html

Spec == Init /\ [][Next]_vars /\ WF_vars(Complete)

CompleteIsProven == status = "complete" =>
    /\ \A p \in 1..N : state[p] \in {"done", "skipped"}
    /\ gates = AllGates /\ open = 0
    /\ (fm => fd)
BudgetHolds == status = "complete" => agents <= Budget
RoundsBounded == status = "complete" => rounds <= MaxRounds
NoDoneAfterOpen == status = "complete" => Ordered
HtmlIsFresh == html => status = "complete"

=============================================================================
