
import json
import re
import sys
from pathlib import Path

from analyzer import analyze_repository
from dockerfile_generator import generate_dockerfile


def get_dockerfile_port(dockerfile_path):
    """Read the first valid EXPOSE port from a Dockerfile."""
    if not dockerfile_path.exists():
        return None

    content = dockerfile_path.read_text(encoding="utf-8", errors="ignore")

    for line in content.splitlines():
        match = re.match(r"\s*EXPOSE\s+(\d+)", line, re.IGNORECASE)

        if match:
            port = int(match.group(1))
            if 1 <= port <= 65535:
                return port

    return None


def get_default_port(analysis):
    """Use common application ports when the port cannot be detected."""
    framework = (analysis.get("framework") or "").lower()
    language = (analysis.get("language") or "").lower()

    defaults = {
        "flask": 8000,
        "fastapi": 8000,
        "django": 8000,
        "express": 3000,
        "next.js": 3000,
        "react": 3000,
        "spring boot": 8080,
    }

    if framework in defaults:
        return defaults[framework]

    if language == "go":
        return 8080

    return None


def prepare_repository(repo_path, metadata_path):
    repo = Path(repo_path).resolve()

    if not repo.is_dir():
        raise RuntimeError(f"Repository folder not found: {repo}")

    print("Analyzing repository...")

    analysis = analyze_repository(repo)

    print("Detected language:", analysis.get("language"))
    print("Detected framework:", analysis.get("framework"))
    print("Detected entry point:", analysis.get("entry_point"))
    print("Detected dependency file:", analysis.get("dependency_file"))

    root_dockerfile = repo / "Dockerfile"
    generated = False

    # Generate a Dockerfile only when the repository root has none.
    if not root_dockerfile.exists():
        print("Root Dockerfile not found. Generating one...")

        dockerfile_content = generate_dockerfile(analysis)

        if not dockerfile_content:
            raise RuntimeError(
                "This repository is not currently supported by our "
                "Dockerfile generator. No Dockerfile was generated."
            )

        root_dockerfile.write_text(
            dockerfile_content,
            encoding="utf-8"
        )

        generated = True
        print("Dockerfile generated successfully.")

    else:
        print("Existing root Dockerfile found. Keeping it unchanged.")

    # Prefer a port explicitly exposed by the root Dockerfile.
    port = get_dockerfile_port(root_dockerfile)

    # Otherwise use the analyzer's detected application port.
    if not port:
        detected = analysis.get("port")

        if detected:
            try:
                detected = int(detected)
                if 1 <= detected <= 65535:
                    port = detected
            except (ValueError, TypeError):
                pass

    # Finally, use a known framework default.
    if not port:
        port = get_default_port(analysis)

    if not port:
        raise RuntimeError(
            "Could not determine the application port. "
            "Please expose or configure the application's port."
        )

    metadata = {
        "language": analysis.get("language"),
        "framework": analysis.get("framework"),
        "entry_point": analysis.get("entry_point"),
        "dependency_file": analysis.get("dependency_file"),
        "dockerfile_generated": generated,
        "application_port": port
    }

    Path(metadata_path).write_text(
        json.dumps(metadata, indent=4),
        encoding="utf-8"
    )

    print("\nRepository preparation completed.")
    print(json.dumps(metadata, indent=4))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(
            "Usage: python3 prepare_repository.py "
            "<repository_folder> <metadata_file>"
        )
        sys.exit(1)

    try:
        prepare_repository(sys.argv[1], sys.argv[2])
    except Exception as error:
        print(f"\nPREPARATION FAILED: {error}")
        sys.exit(1)
