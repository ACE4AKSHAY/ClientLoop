// Render only our template's headings and text. Links and HTML stay inert.
export function IssuePreview({ body }) {
  return (
    <div className="issue-preview">
      {body.split(/\n{2,}/).map((block, i) => {
        if (/^## [^\n]+$/.test(block)) return <h4 key={i}>{block.slice(3)}</h4>;
        if (/^\*\*[^\n]+\*\*$/.test(block))
          return <strong key={i}>{block.slice(2, -2)}</strong>;
        return <p key={i}>{block}</p>;
      })}
    </div>
  );
}
