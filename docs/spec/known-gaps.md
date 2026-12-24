# Known gaps

Where the implementation is limited, or differs from what the app says. Found by reading the code on 2026-12-24;
"Checked" means the behaviour was also reproduced or observed.

## Wrong figures

| Id | Gap | Effect | Checked |
|---|---|---|---|
| GAP-01 | If an exchange rate isn't stored (its download failed), a rate of 1 is used without warning. | A USD holding is valued as if dollars were euros. For pence quotes the division by 100 is lost too. | Yes |
| GAP-02 | Any purchase worth at most 1.5 times a scrip dividend, within its window, is treated as free scrip shares. There is no minimum, several purchases can match, and company equity purchases match too. | Real purchases can lose their cost, overstating the gain. The UI says company equity counts as a normal purchase. | Yes |
| GAP-03 | Statements, ratings and holders are deleted on each load even if their download failed. | A temporary Yahoo failure empties those tabs until the next good load. | No |
| GAP-06 | Yahoo reports some scrip issues as splits, such as SAN.MC on 2020-11-16. | If the customer also recorded those shares, they count twice. | Seen in stored data |

## Unexpected behaviour

| Id | Gap | Effect |
|---|---|---|
| GAP-04 | The transaction form uses the local date, but the service compares it with today's date in UTC. | East of UTC, just after midnight, today's date is rejected as being in the future. |
| GAP-05 | A transaction's ticker is followed before the oversold and missing-price checks. | A rejected transaction can leave a new ticker in Observation. |

## Security

| Id | Gap | Effect |
|---|---|---|
| GAP-07 | Any Google account can sign in, unless the OAuth client itself restricts it. | If the app is reachable by others, they can register and trigger downloads. They can't see other customers' data. |
| GAP-08 | Postgres listens on every network interface, although the override file's comment says localhost. The default password is written in the code. | Other machines on the network may reach the database, unless a firewall blocks them. Checked: it listens on `0.0.0.0:5432`. |

## Not covered

- Fees, withholding tax and cash paid for split fractions
- Editing transactions, and importing or exporting them
- Deleting an account from the app
- Scheduled refresh, backups, and alert notifications
- A base currency per customer
