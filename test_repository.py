from pathlib import Path
from analyzer import analyze_repository
from prepare_repository import prepare_repository


def test_python_without_requirements_is_detected(tmp_path):
    (tmp_path / 'main.py').write_text('print("hello")')
    result = analyze_repository(tmp_path)
    assert result['language'] == 'Python'
    assert result['entry_point'] == 'main.py'


def test_flask_project_generates_dockerfile(tmp_path):
    (tmp_path / 'app.py').write_text('from flask import Flask\napp = Flask(__name__)')
    (tmp_path / 'requirements.txt').write_text('Flask>=3')
    metadata = tmp_path.parent / 'flask-metadata.json'
    prepare_repository(tmp_path, metadata)
    assert (tmp_path / 'Dockerfile').exists()
    assert 'flask' in (tmp_path / 'Dockerfile').read_text().lower()
    assert 'application_port' in metadata.read_text()


def test_static_html_generates_nginx_container(tmp_path):
    (tmp_path / 'index.html').write_text('<h1>hello</h1>')
    metadata = tmp_path.parent / 'html-metadata.json'
    prepare_repository(tmp_path, metadata)
    dockerfile = (tmp_path / 'Dockerfile').read_text()
    assert 'nginx' in dockerfile
    assert 'EXPOSE 80' in dockerfile


def test_invalid_node_manifest_fails_clearly(tmp_path):
    (tmp_path / 'package.json').write_text('{invalid')
    try:
        analyze_repository(tmp_path)
    except RuntimeError as error:
        assert 'invalid JSON' in str(error)
    else:
        raise AssertionError('Invalid package manifest should be rejected')
