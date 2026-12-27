import approvalScreenshot from '../assets/openclaw-approval.png';
import chatScreenshot from '../assets/openclaw-chat.png';

const STEPS = [
  { name: 'You', text: 'Ask a question in plain English.' },
  { name: 'OpenClaw', text: 'Decides which tools it needs, using Gemini to think.' },
  { name: 'MCP connector', text: 'Passes each tool call to this app. MCP is a standard way to give AI agents tools.' },
  { name: 'StudentLife OS', text: 'Checks the request, looks up or saves your data, and logs it.' },
  { name: 'Your approval', text: 'Moving an event or sending an email waits here for you.' },
];

export default function AboutPage() {
  return (
    <section className="about">
      <p className="about-lead">StudentLife OS turns a student&apos;s emails, coursework, calendar and job search into one plan, and asks before it acts.</p>

      <h2>How OpenClaw works here</h2>
      <p><a href="https://openclaw.ai" target="_blank" rel="noopener noreferrer">OpenClaw</a> is an open-source AI agent that runs on your own computer. We connected it to StudentLife OS, so it can read your schedule and help you plan by using the same tools as the rest of the app.</p>
      <ol className="about-flow">
        {STEPS.map((step) => <li key={step.name}><strong>{step.name}</strong><span>{step.text}</span></li>)}
      </ol>

      <h3>An example</h3>
      <div className="about-shots">
        <figure>
          <img src={chatScreenshot} alt="OpenClaw chat. The student says an interview was scheduled from 7 PM to 8 PM. OpenClaw adds it and says the clashing study block needs approval to move." />
          <figcaption>1. A new interview clashes with a study block. OpenClaw adds the interview and asks to move the study block.</figcaption>
        </figure>
        <figure>
          <img src={approvalScreenshot} alt="The Approvals page showing the request to move the study block, with Approve and Reject buttons." />
          <figcaption>2. The request appears on the Approvals page. The study block moves only after you press Approve.</figcaption>
        </figure>
      </div>

      <h3>What keeps it safe</h3>
      <ul>
        <li>OpenClaw gets a short list of StudentLife tools. It cannot run commands or open files on the computer.</li>
        <li>It has no tool for approving requests, so it cannot approve its own.</li>
        <li>Every tool call is checked and logged by StudentLife OS.</li>
      </ul>
      <div className="notice">This demo uses sample data. Install and connect OpenClaw on your computer to enable real data synchronization, live updates, and personalized alerts in StudentLife OS. The screenshots above come from a real session with the same kind of sample data.</div>
    </section>
  );
}
