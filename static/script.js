const form = document.getElementById("deployForm");
const button = document.getElementById("deployButton");
const message = document.getElementById("message");
const pipelinePanel = document.getElementById("pipelinePanel");
let pollTimer = null;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (pollTimer) clearTimeout(pollTimer);
  const repo = document.getElementById("repoUrl").value.trim();
  const target = document.querySelector('input[name="target"]:checked').value;
  button.disabled = true;
  message.textContent = "Submitting deployment request to Jenkins...";
  pipelinePanel.hidden = false;
  document.getElementById("pipelineState").textContent = "Queued";
  document.getElementById("pipelineLog").textContent = "Waiting for Jenkins pipeline output...";
  document.getElementById("buildNumber").textContent = "—";
  document.getElementById("buildResult").textContent = "Queued";
  document.getElementById("appPort").textContent = "—";
  document.getElementById("appUrl").hidden = true;
  document.getElementById("urlUnavailable").hidden = false;
  document.getElementById("secondaryUrlRow").hidden = true;

  try {
    const response = await fetch("/deploy", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo_url: repo, deploy_target: target })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.message || "Could not start deployment.");
    message.textContent = result.message;
    pollStatus(result.queue_url, target);
  } catch (error) {
    message.textContent = error.message;
    document.getElementById("pipelineState").textContent = "Not started";
    button.disabled = false;
  }
});

async function pollStatus(queueUrl, target) {
  try {
    const response = await fetch(`/deployment-status?queue_url=${encodeURIComponent(queueUrl)}&deploy_target=${encodeURIComponent(target)}`);
    const status = await response.json();
    if (!response.ok) throw new Error(status.message || "Unable to read pipeline status.");
    document.getElementById("pipelineState").textContent = status.message || "Pipeline running";
    document.getElementById("buildNumber").textContent = status.build_number || "—";
    document.getElementById("buildResult").textContent = status.result || (status.cancelled ? "Cancelled" : "Running");
    if (status.stage_log) document.getElementById("pipelineLog").textContent = status.stage_log;
    if (status.application_port) document.getElementById("appPort").textContent = status.application_port;
    if (status.application_url) {
      const link = document.getElementById("appUrl");
      link.href = status.application_url;
      link.textContent = status.application_url;
      link.hidden = false;
      document.getElementById("urlUnavailable").hidden = true;
    }
    if (status.secondary_application_url) {
      const secondary = document.getElementById("secondaryAppUrl");
      secondary.href = status.secondary_application_url;
      secondary.textContent = status.secondary_application_url;
      document.getElementById("secondaryUrlRow").hidden = false;
    }
    if (!status.building && status.result) {
      message.textContent = status.result === "SUCCESS" ? "Deployment completed." : "Deployment failed. See pipeline output.";
      button.disabled = false;
      return;
    }
    pollTimer = setTimeout(() => pollStatus(queueUrl, target), 3000);
  } catch (error) {
    document.getElementById("pipelineState").textContent = error.message;
    button.disabled = false;
  }
}
