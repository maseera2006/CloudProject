import os
import app as dashboard


def test_health_endpoint():
    client = dashboard.app.test_client()
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json()['status'] == 'ok'


def test_home_page_loads():
    response = dashboard.app.test_client().get('/')
    assert response.status_code == 200
    assert b'CloudDeploy' in response.data
    assert b'Hybrid cloud' in response.data


def test_invalid_repository_is_rejected():
    response = dashboard.app.test_client().post('/deploy', json={
        'repo_url': 'https://example.com/not-a-repo',
        'deploy_target': 'private'
    })
    assert response.status_code == 400


def test_invalid_target_is_rejected():
    response = dashboard.app.test_client().post('/deploy', json={
        'repo_url': 'https://github.com/example/demo',
        'deploy_target': 'somewhere'
    })
    assert response.status_code == 400


def test_private_requires_configuration(monkeypatch):
    monkeypatch.setattr(dashboard, 'PRIVATE_SERVER_HOST', '')
    monkeypatch.setattr(dashboard, 'JENKINS_USER', 'test')
    monkeypatch.setattr(dashboard, 'JENKINS_TOKEN', 'test')
    response = dashboard.app.test_client().post('/deploy', json={
        'repo_url': 'https://github.com/example/demo',
        'deploy_target': 'private'
    })
    assert response.status_code == 503
    assert 'PRIVATE_SERVER_HOST' in response.get_json()['message']


def test_public_requires_configuration(monkeypatch):
    monkeypatch.setattr(dashboard, 'PUBLIC_SERVER_URL', '')
    monkeypatch.setattr(dashboard, 'PUBLIC_SERVER_HOST', '')
    monkeypatch.setattr(dashboard, 'JENKINS_USER', 'test')
    monkeypatch.setattr(dashboard, 'JENKINS_TOKEN', 'test')
    response = dashboard.app.test_client().post('/deploy', json={
        'repo_url': 'https://github.com/example/demo',
        'deploy_target': 'public'
    })
    assert response.status_code == 503
    assert 'not configured yet' in response.get_json()['message']
