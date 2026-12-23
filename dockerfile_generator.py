
import json
import re


def generate_dockerfile(analysis):

    language = analysis.get("language")
    framework = analysis.get("framework")
    entry_point = analysis.get("entry_point")
    dependency_file = analysis.get("dependency_file")

    # Use detected port or a platform default
    port = analysis.get("port") or 8000

    if not isinstance(port, int) or not 1 <= port <= 65535:
        return None

    # Validate entry point before using it
    if entry_point:
        if (
            entry_point.startswith("/")
            or ".." in entry_point.split("/")
            or not re.fullmatch(r"[A-Za-z0-9_./-]+", entry_point)
        ):
            return None

    # Python applications
    if language == "Python":

        if not entry_point:
            return None

        if dependency_file == "requirements.txt":

            dockerfile = """FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

"""

        elif dependency_file == "pyproject.toml":

            dockerfile = """FROM python:3.12-slim

WORKDIR /app

COPY . .

RUN pip install --no-cache-dir .

"""

        else:
            return None

        if framework == "Flask":

            dockerfile += f"""ENV PORT={port}
EXPOSE {port}

CMD ["python", "-m", "flask", "--app", {json.dumps(entry_point)}, "run", "--host=0.0.0.0", "--port={port}"]
"""

        elif framework == "FastAPI":

            if not entry_point.endswith(".py"):
                return None

            module = entry_point[:-3].replace("/", ".")

            dockerfile += f"""EXPOSE {port}

CMD ["uvicorn", "{module}:app", "--host", "0.0.0.0", "--port", "{port}"]
"""

        elif framework == "Unknown":

            dockerfile += f"""EXPOSE {port}

CMD ["python", {json.dumps(entry_point)}]
"""

        else:
            return None

    # JavaScript applications
    elif language == "JavaScript":

        if not analysis.get("start_script"):
            return None

        if framework != "Express" or not entry_point:
            return None

        dockerfile = f"""FROM node:22-slim

WORKDIR /app

COPY package*.json ./

RUN npm install

COPY . .

ENV PORT={port}
EXPOSE {port}

CMD ["npm", "start"]
"""

    # Java applications using Maven
    elif language == "Java":

        if dependency_file != "pom.xml":
            return None

        dockerfile = """FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /app

COPY . .

RUN mvn package -DskipTests

FROM eclipse-temurin:21-jre

WORKDIR /app

COPY --from=build /app/target/*.jar app.jar

EXPOSE 8080

CMD ["java", "-jar", "app.jar"]
"""

    else:
        return None

    return dockerfile
