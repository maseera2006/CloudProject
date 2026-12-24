import json
import re
import sys
from pathlib import Path
from analyzer import analyze_repository
from dockerfile_generator import generate_dockerfile


def get_dockerfile_port(path):
    if not path.exists():
        return None
    # Dockerfile EXPOSE syntax may declare one or more ports; use the first numeric port.
    match = re.search(r'^\s*EXPOSE\s+(\d+)(?:/\w+)?', path.read_text(encoding='utf-8', errors='ignore'), re.I | re.M)
    if not match:
        return None
    value = int(match.group(1))
    return value if 1 <= value <= 65535 else None


def prepare_repository(repo_path, metadata_path):
    repo = Path(repo_path).resolve()
    if not repo.is_dir():
        raise RuntimeError(f'Repository folder not found: {repo}')
    print('Analyzing repository...')
    analysis = analyze_repository(repo)
    for key in ('language', 'framework', 'entry_point', 'dependency_file', 'package_manager', 'build_script'):
        print(f'Detected {key.replace("_", " ")}:', analysis.get(key))

    dockerfile = repo / 'Dockerfile'
    generated = False
    if not dockerfile.exists():
        print('Root Dockerfile not found. Generating one...')
        content = generate_dockerfile(analysis)
        if not content:
            raise RuntimeError('Automatic deployment could not determine a safe build/start configuration for this repository. It may be a library, monorepo, unsupported language, or require custom services/build steps.')
        dockerfile.write_text(content, encoding='utf-8')
        generated = True
        print('Dockerfile generated successfully.')
    else:
        print('Existing root Dockerfile found. It will be used as supplied.')

    port = get_dockerfile_port(dockerfile) or analysis.get('port')
    try:
        port = int(port)
    except (TypeError, ValueError):
        port = None
    if not port or not 1 <= port <= 65535:
        raise RuntimeError('Could not determine a valid application port. Add an EXPOSE instruction to the Dockerfile or configure a supported application type.')

    metadata = {
        'language': analysis.get('language'), 'framework': analysis.get('framework'),
        'entry_point': analysis.get('entry_point'), 'dependency_file': analysis.get('dependency_file'),
        'package_manager': analysis.get('package_manager'), 'build_script': analysis.get('build_script'),
        'dockerfile_generated': generated, 'application_port': port,
        'port_source': 'Dockerfile EXPOSE' if get_dockerfile_port(dockerfile) else analysis.get('port_source', 'detector default'),
        'notes': analysis.get('notes', [])
    }
    Path(metadata_path).write_text(json.dumps(metadata, indent=4), encoding='utf-8')
    print('\nRepository preparation completed.')
    print(json.dumps(metadata, indent=4))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Usage: python3 prepare_repository.py <repository_folder> <metadata_file>')
        sys.exit(1)
    try:
        prepare_repository(sys.argv[1], sys.argv[2])
    except Exception as error:
        print(f'\nPREPARATION FAILED: {error}')
        sys.exit(1)
