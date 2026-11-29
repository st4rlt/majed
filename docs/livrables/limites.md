# MAJED — limites connues et décisions en attente de l'AFI

Version de démonstration (hackathon AFI, cas d'usage 2), arrêtée le 29/11/2026.
Ce document dit ce que MAJED ne fait pas encore, ce qui reste à confirmer par l'AFI, et ce qu'il ne fera jamais
(règle de non-substitution, cahier des charges § XI.1).

## 1. Ce que MAJED ne fait jamais (par conception)

- MAJED n'approuve, ne rejette, ne signe, ne notifie, ne paie et ne publie rien. L'IA rédige des brouillons
  étiquetés « Recommandation IA » ; seul un utilisateur habilité change un statut officiel.
- Les délais, seuils (art. 5 et 50) et alertes sont calculés par du code, jamais par le modèle de langage.
- Une déclaration soumise ne clôt jamais une étape : seule l'approbation du Super Admin le fait.
- MAJED ne devine aucune donnée : pas de prix estimé, pas de date inventée. Une cellule Excel illisible est gardée
  telle quelle et signalée.

## 2. Limites de la version actuelle

| Domaine | Limite | Conséquence |
|---|---|---|
| Texte juridique | Décret 2014-1039 dans sa **version initiale** (JORT n° 22 du 18/03/2014). Le décret 2018-416 et les modifications suivantes ne sont pas intégrés. | Chaque réponse juridique le signale et renvoie à la version consolidée. |
| Base juridique (données réelles) | Les 215 textes importés sont en brouillon tant que le Super Admin ne les publie pas (`scripts.build_kb --by <e-mail>`). | Sans publication, le chat ne cite aucun passage sur la base réelle. |
| Guides ONMP | 2 PDF scannés ne sont pas lisibles sans OCR arabe. | Ces guides ne sont pas cherchables. |
| Versions dans le temps | Pas de recherche « texte en vigueur à la date X » (annexe 3). | Une seule version, signalée. |
| Jours ouvrables | Les jours fériés tunisiens ne sont pas paramétrés : seuls les week-ends sont exclus. | Le calcul l'indique (« jours fériés non paramétrés »). |
| Délai interne de 15 jours (évaluation) | Inactif tant qu'une note DG n'est pas référencée et validée par le Super Admin. | Jamais présenté comme un délai légal. |
| Commission de contrôle | La compétence (selon les seuils) n'est pas paramétrée. | Le guide d'achat écrit « commission compétente, à confirmer ». |
| Guide d'achat (« je veux acheter 50 PC ») | La nature est déduite de mots-clés (fr / ar / tunisien / en), à confirmer par l'utilisateur ; aucun prix n'est estimé. | Si la nature ou le montant manque, MAJED le demande au lieu de conclure. |
| Pièces jointes | Seuls le nom et la référence de la pièce sont enregistrés, pas le fichier. | La vérification porte sur les références déclarées. |
| Pénalités, paiements (BF14, art. 101–103) | Les règles de délai existent, mais pas de calcul des pénalités ni de suivi des paiements à l'écran. | À faire dans une version suivante. |
| Veille ONMP / HAICOP (annexe 1.3) | Pas de veille automatique. | Les nouveaux textes sont ajoutés à la main par le Super Admin. |
| Acteurs externes | Pas de portail entrepreneur / investisseur. | Un agent AFI saisit les déclarations reçues. |
| Moteur IA | Modèle hébergé à l'extérieur (OpenRouter, Gemma 4 31B). | À valider par l'AFI pour les données sensibles (voir § 3). Seuls les champs utiles sont envoyés. |
| Exploitation | SQLite, un seul serveur ; sans `AUTH_SECRET` fixé, les sessions expirent à chaque redémarrage de l'API. | Fixer `AUTH_SECRET` et prévoir sauvegardes et chiffrement avant tout usage réel. |

## 3. Accès par rôle (choix de cette version)

- Super Admin : décisions et administration (approbations, base juridique, règles, import Excel, audit).
- Admin Expert DG : pilotage (appels d'offres, retards, projets, affectation des tâches).
- Agent AFI : son travail (ses tâches, ses déclarations, les projets et leurs alertes) ; pas d'accès au plan des
  appels d'offres ni à la base juridique (il pose ses questions juridiques au chat).
Ce découpage va au-delà du document d'équipe (qui ouvrait la lecture à tous) : à valider par l'AFI.

## 4. Décisions à prendre par l'AFI

Ces règles ne sont pas inventées : elles sont paramétrables ou marquées « décision en attente ».

Document d'équipe (§ 9) :
1. Les entrepreneurs et investisseurs auront-ils un compte pour déclarer eux-mêmes, ou un agent AFI saisit-il les
   déclarations reçues ? (aujourd'hui : l'agent saisit)
2. Étapes et pièces justificatives exactes du suivi d'un projet Entrepreneur. (aujourd'hui : étapes libres saisies par la DG)
3. Étapes et obligations exactes du suivi d'un projet Investisseur. (idem)
4. Qui reçoit les alertes T-5, T et T+5 : tous les utilisateurs habilités ou seulement les personnes concernées ?
   (aujourd'hui : Super Admin et DG voient toutes les alertes, l'agent seulement celles des projets)
5. Quelles informations sur l'ouverture, l'évaluation et l'attribution existent réellement dans les fichiers AFI ?
6. Quelles données Excel existent et avec quelle structure ? (aujourd'hui : feuille « آجال الصفقات » du tableau 2026)
7. Procédure officielle de validation et de publication des documents préparés par MAJED.

Cahier des charges (§ XIV) :
8. Structure pilote du projet et structure demandeuse officielle.
9. Organisation effective des commissions AFI et décisions de création / désignation en vigueur.
10. Manuel de procédures AFI pour les achats à procédure simplifiée (art. 51).
11. Seuils et version consolidée du décret à retenir à la date de lancement.
12. Référence de la décision ou note interne fixant le délai de 15 jours pour le rapport d'évaluation.
13. Circuits d'approbation, de signature et de notification propres à l'AFI.
14. CCAG applicables aux marchés d'études et de travaux de l'AFI, et leurs versions.
15. Systèmes sources des dates, montants, engagements, paiements, garanties et avancements.
16. Politique de confidentialité et moteurs IA autorisés pour les données sensibles.

## 5. Où vérifier

- Tests automatiques : `backend/tests/` (106 tests ; les 14 tests d'acceptation du document d'équipe sont listés
  avec leur test dans `PROGRESS.md`, étape 7).
- Contrat d'API et énumérations : `docs/MAJED_contract.md`.
- Plan et écarts assumés : `docs/MAJED_PLAN_4H.md`, `PROGRESS.md`.
