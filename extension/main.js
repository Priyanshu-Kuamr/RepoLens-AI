const chatBox = document.getElementById("chatBox");

function addMessage(text, type = "bot") {
  const div = document.createElement("div");
  div.style.margin = "10px";
  div.style.padding = "10px";
  div.style.borderRadius = "8px";

  div.style.background = type === "user" ? "#2563eb" : "#334155";

  div.innerText = text;
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
}

document.getElementById("analyzeBtn").addEventListener("click", async () => {
  const repoUrl = document.getElementById("repoUrl").value;

  addMessage("Analyzing repo...", "bot");

  const res = await fetch("http://127.0.0.1:5000/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repo_url: repoUrl }),
  });

  const data = await res.json();
  addMessage(data.analysis, "bot");
});

document.getElementById("askBtn").addEventListener("click", async () => {
  const question = document.getElementById("question").value;

  addMessage(question, "user");

  const res = await fetch("http://127.0.0.1:5000/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: question }),
  });

  const data = await res.json();
  addMessage(data.answer, "bot");
});
