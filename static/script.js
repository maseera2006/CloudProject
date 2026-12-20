
async function deploy() {
    const repo = document.getElementById("repoUrl").value.trim();
    const message = document.getElementById("message");

    if (repo === "") {
        message.innerText = "Please enter a GitHub repository URL.";
        return;
    }

    message.innerText = "Submitting repository...";

    try {
        const response = await fetch("/deploy", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ repo_url: repo })
        });

        const result = await response.json();
        message.innerText = result.message;

    } catch (error) {
        message.innerText = "Something went wrong.";
    }
}
