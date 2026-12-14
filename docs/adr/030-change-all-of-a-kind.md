# ADR 030: Change every member of a kind at once

Status: accepted (iteration 11, asked for by Thomas 2026-12-14)

## Context

Thomas: "I can't select one profile and change all similar profiles, or give one web frame
another height and apply that to all web frames." The context bar (ADR 027) only changed the
selected member.

## Decision

- New operation `override_kind` (member kind, optional body, changes). It is kept per kind in
  the edit state (`Edits.kind_overrides`), so members generated later (for example after a
  spacing change) get it too. Place fields (frame, offset, position) are refused.
- Order decides per field: a kind change wins over earlier changes to single members, and a
  later change to one member wins over the kind change. `Edits.effective` merges both by the
  order in which they were made.
- Only a member's own changes mark it "aangepast"; a kind change shows once in the history as
  "Alle webspanten: h 1300".
- Context bar: a switch "Alleen deze / Alle <soort> (n)". With "Alle", the members that go
  along are tinted orange in the model and every field in the bar applies to all of them.
  "Similar" means the same kind on the same body (hull, house1, ...).
- Right-click "Selecteer gelijke" selects the member with the switch on "Alle".

We chose a kind-level edit over writing the generator parameters (web frame height, frame
profile, ...) because it works the same for every field and every kind, including
superstructure members and parts that have no generator parameter.

## Consequences

- "Terug naar gegenereerd" on one member removes only that member's own changes; a kind
  change is undone in the history (undo or rollback).
