// Application commune des ateliers. Code original, écrit pour cette formation.

const REMPLACEMENTS = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

// Tout texte venu de l'extérieur passe par ici avant d'entrer dans la page.
export function echapper(texte) {
  return String(texte).replace(/[&<>"']/g, (caractere) => REMPLACEMENTS[caractere]);
}

export function pageTickets(tickets, recherche = "") {
  const lignes = tickets
    .map((ticket) => `<li>[${echapper(ticket.priorite)}] ${echapper(ticket.titre)}</li>`)
    .join("\n");
  return `<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<title>Mini-tickets</title>
<h1>Mini-tickets</h1>
<form><input name="q" value="${echapper(recherche)}"> <button>Chercher</button></form>
<ul>
${lignes}
</ul>
</html>
`;
}
