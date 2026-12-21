// TODO: échapper les points-virgules dans les titres
export const enCsv = (tickets) => tickets.map((t) => `${t.id};${t.titre};${t.priorite}`).join("\n");
