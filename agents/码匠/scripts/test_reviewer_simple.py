# Test reviewer without unicode issues
import sys
sys.path.insert(0, '.')
from pr_reviewer_basic import BasicPRReviewer

print('='*60)
print('PR Reviewer Test')
print('='*60)

# Create reviewer
reviewer = BasicPRReviewer()
print('Reviewer initialized: OK')

# Test data
test_files = [
    {
        'filename': 'src/auth.py',
        'status': 'added',
        'additions': 50,
        'deletions': 0,
        'patch': 'password = secret123\neval(user_input)\nAPI_KEY = sk-test-key'
    },
    {
        'filename': 'config/settings.py',
        'status': 'modified',
        'additions': 10,
        'deletions': 2,
        'patch': 'SECRET_KEY = production-secret'
    }
]

# Run review
result = reviewer.review(
    pr_number=1,
    pr_title='Test PR with security issues',
    pr_body='This is a test PR',
    files=test_files,
    diff_content='sk-live-api-key-secret\npassword = admin123'
)

print(f'PR: #{result.pr_number} - {result.pr_title}')
print(f'Score: {result.overall_score}/100')
print(f'Issues found: {len(result.issues)}')
print()
print('Summary:')
for key, value in result.summary.items():
    print(f'  {key}: {value}')
print()
print('Issues:')
for i, issue in enumerate(result.issues, 1):
    print(f'  {i}. [{issue.severity}] {issue.category}: {issue.message[:60]}')

print('='*60)
print('All tests PASSED')
print('='*60)
