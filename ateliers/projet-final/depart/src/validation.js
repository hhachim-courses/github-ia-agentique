// Application commune des ateliers. Code original, écrit pour cette formation.

export const PRIORITES = ["haute", "moyenne", "basse"];

// Renvoie la liste des problèmes ; une liste vide veut dire « ticket valide ».
export function problemes({ titre, priorite } = {}) {
  const liste = [];
  if (typeof titre !== "string" || titre.trim() === "") {
    liste.push("le titre est obligatoire");
  }
  if (!PRIORITES.includes(priorite)) {
    liste.push(`la priorité doit être : ${PRIORITES.join(", ")}`);
  }
  return liste;
}
