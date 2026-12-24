"""Generate conservative Dockerfiles for commonly detected application types."""
import re
from pathlib import Path


def _port(value, default=8000):
    try:
        n = int(value)
        return n if 1 <= n <= 65535 else default
    except (TypeError, ValueError):
        return default


def _node_install(manager):
    return {
        'pnpm': 'RUN corepack enable && pnpm install --no-frozen-lockfile',
        'yarn': 'RUN corepack enable && (yarn install --immutable || yarn install --frozen-lockfile || yarn install)',
        'bun': 'RUN npm install -g bun && bun install',
        'npm': 'RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi'
    }.get(manager, 'RUN npm install')


def _node_run(manager, script):
    return {'pnpm': f'CMD ["pnpm", "{script}"]', 'yarn': f'CMD ["yarn", "{script}"]',
            'bun': f'CMD ["bun", "run", "{script}"]'}.get(manager, f'CMD ["npm", "run", "{script}"]')


def _static_site(analysis):
    manager = analysis.get('package_manager') or 'npm'
    output = analysis.get('build_output_dir') or 'dist'
    # Vite/Vue/Angular output directories may be nested. Copy the first discovered index.html directory.
    return f'''FROM node:22-alpine AS build
WORKDIR /app
COPY . .
{_node_install(manager)}
RUN {_build_command(manager)}
RUN test -d /app/{output} || (echo "Expected build output directory '{output}' was not created" && exit 1)

FROM nginx:alpine
COPY --from=build /app/{output}/ /usr/share/nginx/html/
RUN printf '%s\\n' 'server {{' ' listen 80;' ' server_name _;' ' root /usr/share/nginx/html;' ' index index.html;' ' location / {{ try_files $uri $uri/ /index.html; }}' '}}' > /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
'''


def _build_command(manager):
    return {'pnpm': 'pnpm run build', 'yarn': 'yarn build', 'bun': 'bun run build'}.get(manager, 'npm run build')


def generate_dockerfile(analysis):
    language = analysis.get('language')
    framework = analysis.get('framework')
    entry = analysis.get('entry_point')
    dependency = analysis.get('dependency_file')
    port = _port(analysis.get('port'))
    if entry and (entry.startswith('/') or '..' in Path(entry).parts or not re.fullmatch(r'[A-Za-z0-9_./-]+', entry)):
        return None

    if language == 'Python':
        if dependency == 'requirements.txt':
            install = 'COPY requirements.txt ./\nRUN pip install --no-cache-dir -r requirements.txt'
        elif dependency == 'pyproject.toml':
            install = 'COPY . .\nRUN pip install --no-cache-dir .'
        elif dependency == 'Pipfile':
            install = 'RUN pip install --no-cache-dir pipenv\nCOPY Pipfile* ./\nRUN pipenv install --system --deploy'
        elif dependency == 'setup.py':
            install = 'COPY . .\nRUN pip install --no-cache-dir .'
        else:
            install = '# No dependency manifest found; standard-library-only application assumed.'
        if framework == 'Flask' and entry:
            module = entry[:-3].replace('/', '.')
            cmd = f'CMD ["python", "-m", "flask", "--app", "{module}", "run", "--host=0.0.0.0", "--port={port}"]'
            if dependency is None:
                install += '\nRUN pip install --no-cache-dir flask'
        elif framework == 'FastAPI' and entry:
            module = entry[:-3].replace('/', '.')
            cmd = f'CMD ["uvicorn", "{module}:app", "--host", "0.0.0.0", "--port", "{port}"]'
            if dependency is None:
                install += '\nRUN pip install --no-cache-dir fastapi uvicorn'
        elif framework == 'Django':
            cmd = f'CMD ["python", "manage.py", "runserver", "0.0.0.0:{port}"]'
            if dependency is None:
                install += '\nRUN pip install --no-cache-dir django'
        elif entry:
            cmd = f'CMD ["python", "{entry}"]'
        else:
            return None
        return f'''FROM python:3.12-slim
WORKDIR /app
{install}
COPY . .
ENV PORT={port} PYTHONUNBUFFERED=1
EXPOSE {port}
{cmd}
'''

    if language == 'JavaScript':
        manager = analysis.get('package_manager') or 'npm'
        if framework in {'Vite', 'Create React App', 'React', 'Vue', 'Angular'} and analysis.get('build_script'):
            return _static_site(analysis)
        if framework == 'Next.js' and analysis.get('build_script'):
            return f'''FROM node:22-alpine
WORKDIR /app
COPY . .
{_node_install(manager)}
RUN {_build_command(manager)}
ENV NODE_ENV=production PORT={port} HOSTNAME=0.0.0.0
EXPOSE {port}
{_node_run(manager, 'start') if analysis.get('start_script') else 'CMD ["npx", "next", "start", "-H", "0.0.0.0", "-p", "' + str(port) + '"]'}
'''
        if framework in {'Express', 'Fastify', 'NestJS', 'Node.js'}:
            if not analysis.get('start_script') and not entry:
                return None
            start = _node_run(manager, 'start') if analysis.get('start_script') else f'CMD ["node", "{entry}"]'
            return f'''FROM node:22-alpine
WORKDIR /app
COPY . .
{_node_install(manager)}
ENV NODE_ENV=production PORT={port} HOST=0.0.0.0
EXPOSE {port}
{start}
'''

    if language == 'Java':
        if dependency == 'pom.xml':
            return f'''FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /app
COPY . .
RUN mvn -B package -DskipTests
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app/target/*.jar /app/app.jar
EXPOSE {port}
CMD ["java", "-jar", "/app/app.jar"]
'''
        if dependency in {'build.gradle', 'build.gradle.kts'}:
            gradle_cmd = './gradlew' if analysis.get('gradle_wrapper') else 'gradle'
            return f'''FROM gradle:8-jdk21 AS build
WORKDIR /app
COPY . .
RUN {gradle_cmd} build --no-daemon -x test
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app/build/libs/*.jar /app/app.jar
EXPOSE {port}
CMD ["java", "-jar", "/app/app.jar"]
'''

    if language == 'Go' and dependency == 'go.mod':
        return f'''FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum* ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/app .
FROM alpine:3.21
WORKDIR /app
COPY --from=build /out/app ./app
ENV PORT={port}
EXPOSE {port}
CMD ["./app"]
'''

    if language == 'Rust' and dependency == 'Cargo.toml':
        return f'''FROM rust:1.85-slim AS build
WORKDIR /app
COPY . .
RUN cargo build --release
RUN APP=$(find target/release -maxdepth 1 -type f -executable ! -name "build-script-*" | head -n 1) && test -n "$APP" && cp "$APP" /app/application
FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /app/application ./application
EXPOSE {port}
CMD ["./application"]
'''

    if language == 'PHP':
        if framework == 'Laravel':
            return '''FROM php:8.3-apache
RUN apt-get update && apt-get install -y unzip git libzip-dev && docker-php-ext-install pdo pdo_mysql zip && a2enmod rewrite
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer
WORKDIR /var/www/html
COPY . .
RUN composer install --no-dev --no-interaction --prefer-dist
RUN sed -i 's!/var/www/html!/var/www/html/public!g' /etc/apache2/sites-available/000-default.conf
EXPOSE 80
'''
        return '''FROM php:8.3-apache
WORKDIR /var/www/html
COPY . .
EXPOSE 80
'''

    if language == 'Ruby' and dependency == 'Gemfile':
        return f'''FROM ruby:3.3-slim
WORKDIR /app
COPY Gemfile* ./
RUN bundle install
COPY . .
ENV RAILS_ENV=production PORT={port}
EXPOSE {port}
CMD ["bundle", "exec", "rails", "server", "-b", "0.0.0.0", "-p", "{port}"]
'''

    if language == 'C#' and dependency and dependency.endswith('.csproj'):
        dll = Path(dependency).stem + '.dll'
        return f'''FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY . .
RUN dotnet publish "{dependency}" -c Release -o /out
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "{dll}"]
'''

    if language == 'HTML':
        return '''FROM nginx:alpine
COPY . /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
'''
    return None
