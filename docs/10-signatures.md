# Signature index

Generated from the Python 3.12 runtime with python -S signatures.py. Run with --check to detect drift. Factory results such as Outcome, Session and Compiled are shown for inspection. Create them through the documented methods. Private names and special operators are omitted. See API reference for input semantics and failure modes.

## decisionroom

### Matrix

```text
Matrix(document: dict) -> None
  .alternatives(facts, target, *, locked=(), costs=None, directions=None, count=3, limit=50000)
  .analyze(limit=50000)
  .batch(records)
  .boundaries(facts)
  .capabilities (property)
  .check(limit=50000)
  .comparator(candidate)
  .compare(candidate, facts)
  .compiled()
  .decide(facts)
  .diff(candidate, *, limit=50000)
  .document (property)
  .evaluate(facts)
  .generate_tests(seed=None)
  .impact(candidate, records)
  .nearest(facts, target, *, locked=(), limit=50000)
  .partial(facts, *, limit=50000)
  .prepare(records)
  .publish() -> 'Matrix'
  .questionnaire(known_facts, question_costs=None)
  .replay(evidence)
  .session(facts)
  .verify_cases(cases)
```

### Outcome

```text
Outcome(value: str | int | tuple, matches: tuple[str, ...], selected: tuple[str, ...], _receipt: str) -> None
  .evidence (property)
  .explain()
  .how_to(target, **options)
  .irrelevant_facts (property)
  .minimal_evidence (property)
  .relevant_facts (property)
  .replay()
  .why()
  .why_not(target)
```

### DecisionTable

```text
DecisionTable()
  .build(*, version: int = 1, domain: str | None = None, mode: str = 'first') -> decisionroom.matrix.Matrix
```

### rule

```text
rule(*tests: decisionroom.dsl.Test, then: str | int) -> decisionroom.declarative.Clause
```

### otherwise

```text
otherwise(value: str | int) -> decisionroom.declarative.Clause
```

### Pipeline

```text
Pipeline(**steps)
  .decide(facts)
  .diagram()
```

### Policy

```text
Policy(*, domain: str, version: int, facts: type[F], routes: type[R], metric: str, flag: str, stop: int, cases: tuple[decisionroom.Case[R], ...]) -> None
  .decide(facts: F) -> decisionroom.Decision[R]
  .from_dict(values: dict) -> decisionroom.Decision[R]
  .replay(evidence: dict) -> decisionroom.Decision[R]
  .table (property)
```

### Case

```text
Case(name: str, route: R, flag: bool | None = None, minimum: int = 0, until: int | None = None) -> None
```

### Decision

```text
Decision(route: R, rule: str, _json: str) -> None
  .evidence (property)
  .explain() -> str
```

## decisionroom.dsl

### Rules

```text
Rules(domain: str, version: int, *columns: decisionroom.dsl.Column[typing.Any], mode: str = 'first')
  .build() -> decisionroom.matrix.Matrix
  .for_model(model: type[typing.Any], *, version: int = 1, domain: str | None = None, mode: str = 'first') -> Self
  .include(library: 'Rules', *, prefix: str = '') -> Self
  .when(name: str, *tests: decisionroom.dsl.Test, then: str | int) -> Self
```

### Bounds

```text
Bounds(low: int | datetime.date | decimal.Decimal, high: int | datetime.date | decimal.Decimal, scale: int = 2) -> None
```

### Column

```text
Column(name: str, spec: dict[str, typing.Any]) -> None
  .is_(value: T) -> decisionroom.dsl.Test
  .is_not(value: T) -> decisionroom.dsl.Test
  .one_of(*values: T) -> decisionroom.dsl.Test
```

### Ordered

```text
Ordered(name: str, spec: dict[str, typing.Any]) -> None
  .is_(value: T) -> decisionroom.dsl.Test
  .is_not(value: T) -> decisionroom.dsl.Test
  .one_of(*values: T) -> decisionroom.dsl.Test
```

### boolean

```text
boolean(name: str) -> decisionroom.dsl.Column[bool]
```

### integer

```text
integer(name: str, low: int, high: int) -> decisionroom.dsl.Ordered[int]
```

### money

```text
money(name: str, low: decimal.Decimal, high: decimal.Decimal, scale: int = 2) -> decisionroom.dsl.Ordered[decimal.Decimal]
```

### calendar

```text
calendar(name: str, low: datetime.date, high: datetime.date) -> decisionroom.dsl.Ordered[datetime.date]
```

### category

```text
category(name: str, *choices: str) -> decisionroom.dsl.Column[str]
```

### infer

```text
infer(model: type[typing.Any]) -> dict[str, decisionroom.dsl.Column[typing.Any]]
```

## decisionroom.analysis

### Partial

```text
Partial(possible_outcomes: frozenset, required_facts: tuple[str, ...]) -> None
  .next_question (property)
  .value (property)
```

### Difference

```text
Difference(total: int, changed: int, regions: tuple, states: int) -> None
  .counterexamples (property)
  .equivalent (property)
  .new_conflicts (property)
  .prove_equivalent()
```

## decisionroom.reason

### Analysis

```text
Analysis(m, limit)
  .conflict_cores (property)
  .redundant_rules (property)
  .review(candidate, *, limit=50000)
  .simplify()
```

### Diagram

```text
Diagram(table, limit=50000)
  .evaluate(facts)
  .regions(limit=10000)
```

### Session

```text
Session(m, facts)
  .decide()
  .evaluate()
  .patch(changes)
  .update(**changes)
```

### minimum

```text
minimum(m, facts, limit=4096)
```

## decisionroom.expressions

### Expressions

```text
Expressions(*, functions=None, derived=None)
  .decide(facts)
  .evaluate(facts)
  .when(name, *conditions, then)
```

### Expr

```text
Expr(op: str, args: tuple) -> None
  .coalesce(x)
  .contains(x)
  .is_(x)
  .is_not(x)
```

### Result

```text
Result(rule: str, value: object, derived: collections.abc.Mapping) -> None
```

### ref

```text
ref(path)
```

### call

```text
call(name, *args)
```

## decisionroom.registry

### Registry

```text
Registry(path, *, reviewers, operators, quorum=1, clock=None)
  .activate(domain, version, actor, reason, *, expected, rollback=False)
  .approve(domain, version, actor, reason)
  .check_approval(domain, version)
  .close()
  .current(domain)
  .get(domain, version=None)
  .history(domain)
  .propose(candidate, baseline=None)
  .resolve(domain, *, effective_on, known_at=None)
  .retire(domain, version, actor, reason)
  .schedule(domain, version, actor, reason, *, start, end=None, replace=False)
  .simulate(domain, records, *, known_at=None)
  .submit(matrix, actor, reason)
```

## decisionroom.release

### BusinessCalendar

```text
BusinessCalendar(holidays: frozenset[datetime.date] = frozenset()) -> None
  .shift(start: datetime.date, days: int) -> datetime.date
```

### Gate

```text
Gate(metric: str, minimum: float) -> None
```

### Release

```text
Release(store: decisionroom.release.Store, candidate: decisionroom.matrix.Matrix, baseline=None)
  .activate(actor, reason)
  .canary(subject, facts, percent)
  .require(*gates)
  .shadow(records)
  .submit(actor, reason, tests=())
  .verify(tests=())
```

### no_new_conflicts

```text
no_new_conflicts()
```

### coverage_at_least

```text
coverage_at_least(fraction)
```

### mutation_score_at_least

```text
mutation_score_at_least(fraction)
```

## decisionroom.dmn

### export_dmn

```text
export_dmn(table, *, extended=False)
```

### load_dmn

```text
load_dmn(text, *, fields, domain, version, extended=False)
```

### compatibility

```text
compatibility(text, **schema)
```

### export_context

```text
export_context(**outputs)
```

### load_context

```text
load_context(text, **schema)
```

### export_pipeline

```text
export_pipeline(pipeline)
```

### load_pipeline

```text
load_pipeline(text, schemas)
```

## decisionroom.batch

### Snapshot

```text
Snapshot(base, records)
  .index(*fields)
  .preview(new, *, incremental=True)
```

## decisionroom.execution

### Compiled

```text
Compiled(table)
  .batch(records, *, workers=1, chunk_size=4096, backend='auto')
```

## decisionroom.testing

### Suite

```text
Suite(m, seed)
  .coverage()
  .export_pytest()
  .mutations()
  .strengthen()
```

## decisionroom.examples

### example

```text
example(domain)
```

### cases

```text
cases(domain)
```
