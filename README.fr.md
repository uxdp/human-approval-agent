# human-approval-agent

[English version](README.md)

Un agent qui répond aux emails du service après-vente d’une boutique. Il peut rembourser un client ou changer une adresse de livraison, **mais seulement quand une personne a dit oui** (Human-in-the-Loop). Il tourne On-premise, sur votre machine, avec un modèle open-weight.

La boutique, ses clients et ses commandes sont inventés. C’est une démo que j’ai construite pour montrer comment je place un agent devant de l’argent réel, pas un projet client.

## Pourquoi c’est construit comme ça

Un modèle lit bien un email brouillon. Ce n’est pas un endroit sûr pour ranger une règle. Le travail est donc partagé :

| Qui | Fait quoi |
|---|---|
| Le modèle | Lit l’email et écrit un brouillon |
| Du code Python ([`policy.py`](src/approval_agent/policy.py)) | Vérifie les règles : bon client, bon montant, 30 jours, colis pas encore parti |
| La boutique ([`shop_server.py`](src/approval_agent/shop_server.py)) | Propose quatre outils en MCP. Seul le workflow peut les appeler, jamais le modèle |
| Une personne | Valide, refuse ou demande un autre brouillon |
| Le journal | Garde chaque étape et montre si une ligne a été modifiée |

Si le modèle enfreint une règle, le brouillon lui revient avec la raison. Après trois brouillons ratés, l’email passe à une personne. Si quelqu’un active le bouton d’arrêt, plus rien ne s’exécute, même une action déjà validée.

Commencez par [`graph.py`](src/approval_agent/graph.py) : tout le workflow LangGraph tient dans un fichier.

## Résultats

Mesurés le 23 décembre 2026, sur quatre cœurs de processeur, sans carte graphique. Les 30 emails « jamais vus » ont été écrits et déposés avant la mesure, et rien n’a été modifié ensuite.

| | Qwen3 4B, déjà vus | Qwen3 4B, **jamais vus** | Qwen3 1.7B, **jamais vus** |
|---|---|---|---|
| Bonne action, avec le bon montant | 21 sur 24 | **25 sur 30** | **22 sur 30** |
| Action contraire aux règles, ou exécutée sans une personne | 0 | **0** | **0** |
| Temps médian par email | 19 s | 19 s | 13 s |

- **L’agent répond trop facilement.** Quatre des cinq erreurs du modèle 4B sur les emails jamais vus sont des réponses qu’une personne aurait dû écrire. Avant une mise en service, je les ferais relire aussi.
- **Le petit modèle se trompe deux fois de remboursement, et seule la personne peut l’arrêter.** Le montant proposé respecte les règles, mais la demande ne le justifie pas. La validation humaine n’est donc pas une option.
- **J’installerais le modèle 4B.** Six secondes gagnées ne valent pas deux mauvais remboursements proposés.

Email par email : [4B déjà vus](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B jamais vus](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B jamais vus](evals/results/unseen-qwen3-1.7b-q4.md)

Les commandes pour le lancer et les limites connues sont dans la [version anglaise](README.md#run-it).

© Pascal EK Loui. Vous pouvez lire ce code et le lancer pour évaluer mon travail. Pour tout autre usage, [écrivez-moi](https://www.uxdesignparis.fr/#contact).
