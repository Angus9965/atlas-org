"""Validate, score, and dependency-order product opportunities.

Score = Reach * Impact * Confidence / Effort * (1 - Risk).
Confidence and risk are explicit evidence judgments, never invented facts.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REQUIRED_TEXT = ('id', 'title', 'problem', 'targetUser', 'benefit', 'owner')
REQUIRED_LIST = ('acceptance', 'tests', 'sourceEvidence')


@dataclass
class Opportunity:
    id: str
    title: str
    problem: str
    targetUser: str
    benefit: str
    owner: str
    reach: float
    impact: float
    confidence: float
    effort: float
    risk: float
    dependencies: list[str] = field(default_factory=list)
    acceptance: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    sourceEvidence: list[str] = field(default_factory=list)
    complexity: str = 'medium'

    @property
    def score(self) -> float:
        return round(self.reach * self.impact * self.confidence / self.effort * (1 - self.risk), 4)


def validate(item: dict) -> Opportunity:
    for name in REQUIRED_TEXT:
        if not isinstance(item.get(name), str) or not item[name].strip():
            raise ValueError(f'{name or "unknown"}: {name} is required')
    for name in REQUIRED_LIST:
        values = item.get(name)
        if not isinstance(values, list) or not values or not all(isinstance(x, str) and x.strip() for x in values):
            raise ValueError(f'{item.get("id", "unknown")}: {name} must be a nonempty string list')
    opportunity = Opportunity(**{key: value for key, value in item.items() if key in Opportunity.__dataclass_fields__})
    if opportunity.reach <= 0:
        raise ValueError(f'{opportunity.id}: reach must be positive')
    if not 0.5 <= opportunity.impact <= 3:
        raise ValueError(f'{opportunity.id}: impact must be between 0.5 and 3')
    if not 0 <= opportunity.confidence <= 1:
        raise ValueError(f'{opportunity.id}: confidence must be between 0 and 1')
    if opportunity.effort <= 0:
        raise ValueError(f'{opportunity.id}: effort must be positive')
    if not 0 <= opportunity.risk <= 1:
        raise ValueError(f'{opportunity.id}: risk must be between 0 and 1')
    if opportunity.complexity not in {'low', 'medium', 'high'}:
        raise ValueError(f'{opportunity.id}: invalid complexity')
    return opportunity


def prioritize(items: list[dict]) -> list[Opportunity]:
    opportunities = [validate(item) for item in items]
    by_id = {item.id: item for item in opportunities}
    if len(by_id) != len(opportunities):
        raise ValueError('Opportunity IDs must be unique')
    for item in opportunities:
        for dependency in item.dependencies:
            if dependency not in by_id:
                raise ValueError(f'{item.id}: unknown dependency {dependency}')
            if dependency == item.id:
                raise ValueError(f'{item.id}: self dependency')
    ordered: list[Opportunity] = []
    temporary, permanent = set(), set()

    def visit(item: Opportunity) -> None:
        if item.id in permanent:
            return
        if item.id in temporary:
            raise ValueError(f'Dependency cycle includes {item.id}')
        temporary.add(item.id)
        for dependency in by_id[item.id].dependencies:
            visit(by_id[dependency])
        temporary.remove(item.id)
        permanent.add(item.id)
        ordered.append(item)

    for item in sorted(opportunities, key=lambda x: (-x.score, x.id)):
        visit(item)
    # Dependencies may pull a lower-scoring prerequisite earlier; preserve that
    # topological constraint while retaining score order within each frontier.
    return ordered


def backlog_markdown(items: list[Opportunity], title: str) -> str:
    lines = [f'# {title}', '', 'Score = Reach × Impact × Confidence ÷ Effort × (1 − Risk).', '',
             '| Rank | Feature | Score | Complexity | Dependencies | Owner |', '|---:|---|---:|---|---|---|']
    for index, item in enumerate(items, 1):
        dependencies = ', '.join(item.dependencies) or '—'
        lines.append(f'| {index} | {item.title} | {item.score:.4f} | {item.complexity} | {dependencies} | {item.owner} |')
    lines.extend(['', '## Feature contracts', ''])
    for index, item in enumerate(items, 1):
        lines.extend([f'### {index}. {item.title}', '', f"- **Problem:** {item.problem}", f"- **Target user:** {item.targetUser}",
                      f"- **Expected benefit:** {item.benefit}", f"- **Reach / impact / confidence / effort / risk:** {item.reach} / {item.impact} / {item.confidence} / {item.effort} / {item.risk}",
                      f"- **Acceptance:** {'; '.join(item.acceptance)}", f"- **Tests:** {'; '.join(item.tests)}",
                      f"- **Evidence:** {'; '.join(item.sourceEvidence)}", ''])
    return '\n'.join(lines) + '\n'


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--title', default='Prioritized product backlog')
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding='utf-8-sig'))
    items = prioritize(data['opportunities'] if isinstance(data, dict) else data)
    args.output.mkdir(parents=True, exist_ok=True)
    serializable = [{**item.__dict__, 'score': item.score} for item in items]
    (args.output / 'prioritized-backlog.json').write_text(json.dumps({'generatedAt': datetime.now(timezone.utc).isoformat(), 'opportunities': serializable}, indent=2), encoding='utf-8')
    (args.output / 'prioritized-backlog.md').write_text(backlog_markdown(items, args.title), encoding='utf-8')
    print(json.dumps({'opportunityCount': len(items), 'orderedIds': [item.id for item in items], 'output': str(args.output)}, indent=2))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError) as error:
        print(json.dumps({'error': str(error)}))
        sys.exit(1)
