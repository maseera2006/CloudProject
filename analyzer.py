"""Best-effort repository detector for common deployable application projects."""
import json
import os
import re
from pathlib import Path

IGNORED = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.pytest_cache',
           '.mypy_cache', '.idea', '.vscode', 'coverage', '.next', 'dist', 'build',
           'target', 'bin', 'obj', '.terraform', '.gradle'}


def read(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='ignore')
    except OSError:
        return ''


def _root_files(files):
    return {Path(f).name for f in files if '/' not in f}


def analyze_repository(repo_path):
    root = Path(repo_path).resolve()
    if not root.is_dir():
        raise RuntimeError(f'Repository folder not found: {root}')

    files = []
    for current, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORED]
        for name in names:
            if name.lower() in {'.env', '.env.local', '.env.production'}:
                continue
            files.append((Path(current) / name).relative_to(root).as_posix())
    names = _root_files(files)
    result = {
        'language': 'Unknown', 'framework': 'Unknown', 'dependency_file': None,
        'dockerfile_exists': 'Dockerfile' in names, 'entry_point': None,
        'port': None, 'port_source': None, 'start_script': None, 'build_script': None,
        'package_manager': None, 'build_output_dir': None, 'project_files': files,
        'notes': []
    }

    # Node.js projects: inspect root manifest and lockfiles.
    package_path = root / 'package.json'
    if package_path.exists():
        try:
            package = json.loads(read(package_path))
        except (json.JSONDecodeError, TypeError):
            raise RuntimeError('package.json is invalid JSON; cannot safely determine Node.js build commands.')
        scripts = package.get('scripts') or {}
        deps = {**(package.get('dependencies') or {}), **(package.get('devDependencies') or {})}
        result.update(language='JavaScript', dependency_file='package.json',
                      start_script=scripts.get('start'), build_script=scripts.get('build'))
        if 'pnpm-lock.yaml' in names:
            manager = 'pnpm'
        elif 'yarn.lock' in names:
            manager = 'yarn'
        elif {'bun.lock', 'bun.lockb'} & names:
            manager = 'bun'
        else:
            manager = 'npm'
        result['package_manager'] = manager
        if 'next' in deps:
            framework = 'Next.js'
        elif '@angular/core' in deps:
            framework = 'Angular'
        elif 'vue' in deps:
            framework = 'Vue'
        elif 'react-scripts' in deps:
            framework = 'Create React App'
        elif 'vite' in deps:
            framework = 'Vite'
        elif 'react' in deps:
            framework = 'React'
        elif 'express' in deps:
            framework = 'Express'
        elif 'fastify' in deps:
            framework = 'Fastify'
        elif '@nestjs/core' in deps:
            framework = 'NestJS'
        else:
            framework = 'Node.js'
        result['framework'] = framework
        if framework in {'Vite', 'Create React App', 'React', 'Vue', 'Angular'} and scripts.get('build'):
            result['build_output_dir'] = 'build' if framework == 'Create React App' else 'dist'
            result.update(port=80, port_source='static site')
        else:
            result['port'] = 3000
            candidates = ('server.js', 'app.js', 'index.js', 'main.js', 'server.ts', 'src/main.ts')
            result['entry_point'] = next((x for x in candidates if x in files), package.get('main'))
            if not scripts.get('start') and not result['entry_point']:
                result['notes'].append('No start script or recognized Node.js entry point was found.')

    # Python: requirements are optional; standard-library-only projects are supported.
    elif ('pyproject.toml' in names or 'requirements.txt' in names or 'Pipfile' in names
          or any(f.endswith('.py') for f in files)):
        result.update(language='Python', port=8000)
        result['dependency_file'] = next((x for x in ('requirements.txt', 'pyproject.toml', 'Pipfile', 'setup.py') if x in names), None)
        manifests = '\n'.join(read(root / x) for x in ('requirements.txt', 'pyproject.toml', 'Pipfile', 'setup.py') if (root / x).exists()).lower()
        all_python = '\n'.join(read(root / f) for f in files if f.endswith('.py'))[:500000]
        if 'fastapi' in manifests or re.search(r'from\s+fastapi\s+import|import\s+fastapi', all_python):
            result.update(framework='FastAPI', port=8000)
        elif 'flask' in manifests or re.search(r'from\s+flask\s+import|import\s+flask', all_python):
            result.update(framework='Flask', port=8000)
        elif 'django' in manifests or 'manage.py' in names:
            result.update(framework='Django', port=8000)
        else:
            result['framework'] = 'Python'
        candidates = ('manage.py', 'app.py', 'main.py', 'server.py', 'run.py', 'wsgi.py', 'asgi.py')
        matches = [f for f in files if Path(f).name in candidates]
        result['entry_point'] = sorted(matches, key=lambda x: (x.count('/'), candidates.index(Path(x).name)))[0] if matches else None
        if not result['entry_point'] and result['framework'] == 'Python':
            result['notes'].append('No conventional Python entry point found; a custom start command may be required.')

    elif 'pom.xml' in names or 'build.gradle' in names or 'build.gradle.kts' in names or any(f.endswith('.java') for f in files):
        pom = read(root / 'pom.xml').lower()
        gradle = read(root / 'build.gradle') + read(root / 'build.gradle.kts')
        dep = 'pom.xml' if 'pom.xml' in names else ('build.gradle' if 'build.gradle' in names else ('build.gradle.kts' if 'build.gradle.kts' in names else None))
        result.update(language='Java', framework='Spring Boot' if 'spring-boot' in pom + gradle.lower() else 'Java', dependency_file=dep, port=8080)
        if dep is None:
            result['notes'].append('Java source found without Maven or Gradle metadata; automatic build may not be possible.')
    elif 'go.mod' in names:
        result.update(language='Go', framework='Go', dependency_file='go.mod', port=8080)
    elif 'Cargo.toml' in names:
        result.update(language='Rust', framework='Rust', dependency_file='Cargo.toml', port=8080)
    elif 'composer.json' in names or any(f.endswith('.php') for f in files):
        result.update(language='PHP', framework='Laravel' if 'artisan' in names else 'PHP', dependency_file='composer.json' if 'composer.json' in names else None, port=80)
    elif 'Gemfile' in names or any(f.endswith('.rb') for f in files):
        result.update(language='Ruby', framework='Rails' if 'config.ru' in names or 'rails' in read(root / 'Gemfile').lower() else 'Ruby', dependency_file='Gemfile' if 'Gemfile' in names else None, port=3000)
    else:
        csproj = next((f for f in files if f.endswith('.csproj')), None)
        if csproj:
            result.update(language='C#', framework='ASP.NET Core', dependency_file=csproj, entry_point=csproj, port=8080)
        elif any(f.lower() == 'index.html' for f in files):
            result.update(language='HTML', framework='Static HTML', entry_point=next(f for f in files if Path(f).name.lower() == 'index.html'), port=80, port_source='static site')
            result['notes'].append('Static HTML detected; no build step is required.')

    # Dockerfile EXPOSE is the best available declared internal port hint.
    dockerfile = root / 'Dockerfile'
    if dockerfile.exists():
        match = re.search(r'^\s*EXPOSE\s+(\d+)', read(dockerfile), re.I | re.M)
        if match:
            result['port'] = int(match.group(1))
            result['port_source'] = 'Dockerfile'
    return result
