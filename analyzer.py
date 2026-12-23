
import os
import json
import re
import tomllib
from pathlib import Path


IGNORED_FOLDERS = {
    ".git", "venv", ".venv", "node_modules",
    "__pycache__", ".pytest_cache", "dist", "build",
    "repositories", ".idea", ".vscode", "coverage"
}

DEPENDENCY_FILES = [
    "requirements.txt", "pyproject.toml", "Pipfile",
    "package.json", "pom.xml", "build.gradle",
    "build.gradle.kts", "go.mod", "Cargo.toml"
]


def read_file(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="ignore")
    except (OSError, UnicodeError):
        return ""


def analyze_repository(repo_path):

    root = Path(repo_path)

    result = {
        "language": "Unknown",
        "framework": "Unknown",
        "dependency_file": None,
        "dockerfile_exists": False,
        "entry_point": None,
        "port": None,
        "port_source": None,
        "start_script": None,
        "project_files": []
    }

    # Collect project files
    for current_root, directories, filenames in os.walk(root):

        directories[:] = [
            folder for folder in directories
            if folder not in IGNORED_FOLDERS
        ]

        for filename in filenames:
            if filename == ".env":
                continue

            full_path = Path(current_root) / filename
            relative_path = full_path.relative_to(root).as_posix()

            result["project_files"].append(relative_path)

    files = set(result["project_files"])

    # Detect Dockerfile
    dockerfiles = [
        file for file in files
        if Path(file).name.lower() == "dockerfile"
    ]

    result["dockerfile_exists"] = bool(dockerfiles)

    # Detect programming language
    if any(f.endswith(".py") for f in files) or any(
        f.endswith(("requirements.txt", "pyproject.toml", "Pipfile"))
        for f in files
    ):
        result["language"] = "Python"

    elif "package.json" in files or any(
        f.endswith((".js", ".jsx", ".ts", ".tsx")) for f in files
    ):
        result["language"] = "JavaScript"

    elif "pom.xml" in files or any(
        f.endswith(".java") for f in files
    ):
        result["language"] = "Java"

    elif "go.mod" in files:
        result["language"] = "Go"

    elif "Cargo.toml" in files:
        result["language"] = "Rust"

    # Detect dependency file
    for dependency in DEPENDENCY_FILES:
        if dependency in files:
            result["dependency_file"] = dependency
            break

    # Read root dependency files
    requirements = read_file(root / "requirements.txt").lower()
    pyproject_text = read_file(root / "pyproject.toml").lower()

    package = {}

    if (root / "package.json").exists():
        try:
            package = json.loads(read_file(root / "package.json"))
        except json.JSONDecodeError:
            package = {}

    # Detect Python framework
    if result["language"] == "Python":

        python_dependencies = requirements + "\n" + pyproject_text

        if "fastapi" in python_dependencies:
            result["framework"] = "FastAPI"

        elif "flask" in python_dependencies:
            result["framework"] = "Flask"

        elif "django" in python_dependencies:
            result["framework"] = "Django"

    # Detect JavaScript framework
    elif result["language"] == "JavaScript":

        dependencies = {
            **package.get("dependencies", {}),
            **package.get("devDependencies", {})
        }

        if "next" in dependencies:
            result["framework"] = "Next.js"

        elif "express" in dependencies:
            result["framework"] = "Express"

        elif "react" in dependencies:
            result["framework"] = "React"

        result["start_script"] = package.get(
            "scripts", {}
        ).get("start")

    # Detect Java framework
    elif result["language"] == "Java":

        pom_content = read_file(root / "pom.xml").lower()

        if "spring-boot" in pom_content:
            result["framework"] = "Spring Boot"

    # Detect entry point
    entry_candidates = [
        "app.py", "main.py", "server.py", "run.py",
        "manage.py", "wsgi.py", "asgi.py",
        "server.js", "index.js", "app.js",
        "server.ts", "index.ts", "Main.java"
    ]

    for candidate in entry_candidates:
        matches = [
            file for file in files
            if Path(file).name == candidate
        ]

        if matches:
            result["entry_point"] = sorted(matches)[0]
            break

    # Detect application port from existing Dockerfile
    for dockerfile in dockerfiles:

        content = read_file(root / dockerfile)

        match = re.search(
            r"^\s*EXPOSE\s+(\d+)",
            content,
            re.IGNORECASE | re.MULTILINE
        )

        if match:
            result["port"] = int(match.group(1))
            result["port_source"] = "Dockerfile"
            break

    # Detect port in Python applications
    if result["port"] is None and result["language"] == "Python":

        for file in sorted(files):

            if not file.endswith(".py"):
                continue

            content = read_file(root / file)

            patterns = [
                r"\bapp\s*\.\s*run\s*\([^)]*?\bport\s*=\s*(\d+)",
                r"\buvicorn\.run\s*\([^)]*?\bport\s*=\s*(\d+)",
                r"\bport\s*=\s*(\d+)"
            ]

            for pattern in patterns:

                match = re.search(
                    pattern, content, re.DOTALL
                )

                if match:
                    result["port"] = int(match.group(1))
                    result["port_source"] = "Application code"
                    break

            if result["port"] is not None:
                break

    # Detect JavaScript application port
    if result["port"] is None and result["language"] == "JavaScript":

        for file in sorted(files):

            if not file.endswith((".js", ".ts")):
                continue

            content = read_file(root / file)

            patterns = [
                r"\.listen\s*\(\s*(\d+)",
                r"\bport\s*[:=]\s*(\d+)"
            ]

            for pattern in patterns:

                match = re.search(pattern, content)

                if match:
                    result["port"] = int(match.group(1))
                    result["port_source"] = "Application code"
                    break

            if result["port"] is not None:
                break

    return result
