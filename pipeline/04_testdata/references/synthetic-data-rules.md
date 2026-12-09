# Synthetic data rules

Layer 3 reference. Stage 04 uses it. It stays the same between runs.

## Source of values
1. All values are fake. Do not copy a value from reference data, from the target database or from a real person.
2. Take from findings only the shape of the attack (field names, the kind of payload).
3. Do not use real names, real addresses, real case numbers or real hostnames.

## Fake markers
| Data | Marker |
|---|---|
| Email | `name@example.invalid` |
| Phone | `555-01xx` (for example `250-555-0123`) |
| Host or URL | `example.invalid`, `localhost` |
| Names | `Test`, `Sample`, `Fixture` plus a number |
| IDs | prefix `SYN-` |
| Secrets | do not make any. Use the word `REDACTED-FAKE`. |

## Hostile payloads (for exploit tests)
1. A payload must be inert. It must not call out, load a remote file or change data.
2. Detect an execution with a local marker, for example `window.__xss = 1`. Do not use `alert`.
3. Use only on a unit test, a local page or a throwaway database. Never on a shared or live system.
4. Give each hostile case a benign twin (a normal value of the same kind).

## Edge cases to include
Empty value. Maximum length. Accented letters. An apostrophe. An ampersand. A value that is already encoded. Leading and trailing spaces.

## Where the data goes
- The fixtures stay in this repository, in `pipeline/04_testdata/output/`.
- A fixture can be copied into the fork as test code. It must pass these rules, because the fork is public.
- Do not put an exploit write-up in the fork. Put only the test and its data.

## Random generation
Prefer fixed values. If code generates values, write the seed in the manifest so a second person gets the same data.
