------------------------------ MODULE pipeline ------------------------------
(* To check: java -cp tla2tools.jar tlc2.TLC -config pipeline.cfg pipeline.tla
   Covers: skills/docx-reverse-pandoc/scripts/run.py and phases.json (run.py is the same file in pdf-reverse-pandoc).
   Sync commit: 1dedfa4
   One action per run.py command, with only the guards that command has. Line numbers are in run.py. *)
EXTENDS Naturals, Sequences

CONSTANTS N, MaxRounds, Budget
VARIABLES state, rounds, agents, gates, open, status
vars == <<state, rounds, agents, gates, open, status>>

PhaseState == {"pending", "done", "skipped"}
AllGates == {"fonts", "structure", "fidelity", "look"}

Init == /\ state = [p \in 1..N |-> "pending"]
        /\ rounds = 0 /\ agents = 0 /\ gates = {} /\ open = 0 /\ status = "in_progress"

Reopened == status' = IF status = "complete" THEN "in_progress" ELSE status

Prefix(p) == \A q \in 1..(p-1) : state[q] \in {"done", "skipped"}
Ordered == \A p \in 1..N : state[p] = "done" => Prefix(p)

(* phase, lines 110-127: any state, no order check, reopens. A done fix phase adds a round; bounded here to keep the space finite. *)
Phase(p, s) == /\ state' = [state EXCEPT ![p] = s] /\ Reopened /\ UNCHANGED <<rounds, agents, gates, open>>
Fix == /\ rounds <= MaxRounds /\ rounds' = rounds + 1 /\ Reopened /\ UNCHANGED <<state, agents, gates, open>>

(* agents, lines 110-111 and 150-152: any number, reopens. *)
Agents(n) == /\ agents' = n /\ Reopened /\ UNCHANGED <<state, rounds, gates, open>>

(* gates, lines 110-111 and 128-132: replaces every recorded gate, reopens. gates holds the passing ones. *)
Gates(g) == /\ gates' = g /\ Reopened /\ UNCHANGED <<state, rounds, agents, open>>

(* finding add, lines 110 and 135-138: reopens. *)
Open == /\ open < 2 /\ open' = open + 1 /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates>>

(* finding resolve, lines 110-111 and 139-144: any state, including open again, reopens. *)
Resolve == /\ open > 0 /\ open' = open - 1 /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates>>
Reopen == /\ open < 2 /\ open' = open + 1 /\ Reopened /\ UNCHANGED <<state, rounds, agents, gates>>

(* stop, lines 145-149. *)
Stop == /\ status' = "incomplete" /\ UNCHANGED <<state, rounds, agents, gates, open>>

(* report, lines 159-174 with validate, lines 38-87: checks phases before report, marks report done, completes. *)
Complete == /\ \A p \in 1..(N-1) : state[p] \in {"done", "skipped"}
            /\ rounds <= MaxRounds /\ agents <= Budget /\ gates = AllGates /\ open = 0
            /\ state' = [state EXCEPT ![N] = "done"] /\ status' = "complete"
            /\ UNCHANGED <<rounds, agents, gates, open>>

Next == \/ \E p \in 1..N, s \in PhaseState : Phase(p, s)
        \/ \E n \in 0..(Budget + 1) : Agents(n)
        \/ \E g \in SUBSET AllGates : Gates(g)
        \/ Fix \/ Open \/ Resolve \/ Reopen \/ Stop \/ Complete

Spec == Init /\ [][Next]_vars /\ WF_vars(Complete)

CompleteIsProven == status = "complete" =>
    /\ \A p \in 1..N : state[p] \in {"done", "skipped"}
    /\ gates = AllGates /\ open = 0
BudgetHolds == status = "complete" => agents <= Budget
RoundsBounded == status = "complete" => rounds <= MaxRounds
NoDoneAfterOpen == status = "complete" => Ordered

=============================================================================
