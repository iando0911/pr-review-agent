from pathlib import Path

import yaml


def test_gemini_workflow_separates_provider_secrets_and_pins_endpoint() -> None:
    workflow = yaml.load(
        Path('.github/workflows/pr-review.yml').read_text(encoding='utf-8'),
        Loader=yaml.BaseLoader,
    )
    steps = workflow['jobs']['review']['steps']
    env = next(step['env'] for step in steps if step.get('name') == 'Review PR through GitHub API')
    assert 'secrets.PR_REVIEW_GEMINI_API_KEY' in env['AI_API_KEY']
    assert 'head.repo.full_name == github.repository' in env['AI_API_KEY']
    assert 'secrets.PR_REVIEW_AI_API_KEY' not in env['AI_API_KEY']
    assert env['AI_BASE_URL'] == 'https://generativelanguage.googleapis.com/v1beta/openai/'
    assert 'gemini-3.5-flash-lite' in env['AI_MODEL']
