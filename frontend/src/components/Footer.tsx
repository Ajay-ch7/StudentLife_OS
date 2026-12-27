const CONTRIBUTORS = [
  { name: 'Ajay Chakali', linkedIn: 'https://www.linkedin.com/in/ajaychakali/' },
  { name: 'Kriti Karunam', linkedIn: 'https://www.linkedin.com/in/kritikarunam' },
];

export default function Footer() {
  return (
    <footer className="site-footer">
      <span>Built by</span>
      {CONTRIBUTORS.map(({ name, linkedIn }) => (
        <a key={name} href={linkedIn} target="_blank" rel="noopener noreferrer" aria-label={`${name} on LinkedIn (opens in a new tab)`}>
          <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true"><path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45z" /></svg>
          {name}
        </a>
      ))}
    </footer>
  );
}
