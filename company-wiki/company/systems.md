---
owner: [person or role]
source: [where this fact came from]
verified_on: [YYYY-MM-DD]
review_every: 90d
status: draft
---

# Systems of record

Which system holds which record, and which one wins when two disagree. This is the page that stops an agent from trusting the wrong copy.

## The systems

| System | What it is for | Authoritative for | Known limitation | Owner |
|---|---|---|---|---|
| {{system_name}} | {{purpose}} | {{the records this system is the truth for}} | {{what it gets wrong or lags on}} | {{owner}} |

If you cannot fill the "Authoritative for" column, you do not need the row yet.

## When two systems disagree

The system marked authoritative for that record wins. If neither is marked, stop and ask the owner of this page, then mark one.

## How agents reach these systems

| System | Access today | Who approves a write |
|---|---|---|
| {{system_name}} | {{none, read only, or read and write}} | {{role}} |

Credentials are never written on this page or anywhere in this repo.
