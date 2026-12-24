# human-approval-agent

[English version](README.md)

Un agent qui répond aux emails du service après-vente d’une boutique. Il peut rembourser un client ou changer une adresse de livraison, **mais seulement quand une personne a dit oui** (Human-in-the-Loop). Il tourne On-premise, sur votre machine, avec un modèle open-weight.

La boutique, ses clients et ses commandes sont inventés. C’est une démo que j’ai construite pour montrer comment je place un agent devant de l’argent réel, pas un projet client.

## En cinq étapes, sans jargon

1. **Lire.** Un email arrive. L’agent comprend ce que veut le client et de quelle commande il parle.
2. **Vérifier.** Il ouvre la commande et prépare un brouillon. Des règles fixes, pas l’IA, contrôlent le client, le montant et les dates.
3. **Demander.** Une personne voit l’email, la commande et le brouillon sur le même écran. Elle dit oui, non, ou recommence.
4. **Agir.** Le remboursement part seulement après un oui. Une seule fois.
5. **Noter.** Chaque étape est écrite dans un journal que votre équipe peut lire.

## Pourquoi c’est construit comme ça

Un modèle lit bien un email brouillon. Ce n’est pas un endroit sûr pour ranger une règle. Le travail est donc partagé :

| Qui | Fait quoi |
|---|---|
| Le modèle | Lit l’email et écrit un brouillon |
| Du code Python ([`policy.py`](src/approval_agent/policy.py)) | Vérifie les règles : bon client, bon montant, 30 jours, colis pas encore parti |
| La boutique ([`shop_server.py`](src/approval_agent/shop_server.py)) | Propose cinq outils en MCP et revérifie chaque remboursement. Seul le workflow peut les appeler, jamais le modèle |
| Une personne | Valide, refuse ou demande un autre brouillon |
| Le journal | Garde chaque étape et montre si une ligne a été modifiée |

Si le modèle enfreint une règle, le brouillon lui revient avec la raison. Après trois brouillons ratés, l’email passe à une personne. Si quelqu’un active le bouton d’arrêt, plus rien ne s’exécute, même une action déjà validée.

Commencez par [`graph.py`](src/approval_agent/graph.py) : tout le workflow LangGraph tient dans un fichier.

## Quand quelque chose se passe mal

| Ce qui arrive | Ce que fait l’agent |
|---|---|
| L’email est vide, ou beaucoup trop long | Il le passe à une personne, sans interroger le modèle |
| Le fichier d’emails est abîmé | Il s’arrête avec un message clair |
| Le modèle est en panne ou répond n’importe quoi | Il passe l’email à une personne et note la raison dans le journal |
| La boutique ne répond pas avant la décision | Il passe l’email à une personne |
| La boutique ne répond pas pendant le remboursement | Il affiche « non confirmé ». `approval-agent retry` termine le travail, et la boutique refuse de payer deux fois |
| Deux emails demandent le même remboursement | Le second passe à une personne |
| L’email essaie de donner des ordres à l’IA | Les règles ne changent pas, et une personne décide de chaque remboursement |
| L’ordinateur s’éteint en plein travail | `approval-agent retry` reprend à la dernière étape terminée |
| Le journal est abîmé | Il s’arrête avant d’agir |

**Clés et données.** Les clés du modèle sont lues dans des variables d’environnement, jamais dans le code. Le modèle tourne sur votre machine : les emails n’en sortent pas. Le modèle ne peut pas toucher à la boutique. Les messages d’erreur ne répètent jamais ce que le client a écrit.

Chaque ligne a son test, dans [`test_edge_cases.py`](tests/test_edge_cases.py) ou [`test_agent.py`](tests/test_agent.py). Plusieurs viennent d’un audit : j’ai fait relire le code par une autre IA, dans une session séparée, avec pour consigne d’être un ingénieur sécurité très strict. Elle a trouvé trois failles sérieuses alors que tous mes tests passaient. [Ce qu’elle a trouvé et ce que j’ai changé](docs/audit.md) (en anglais).

## Résultats

Mesurés le 24 décembre 2026, sur quatre cœurs de processeur, sans carte graphique. Les 30 emails « jamais vus » ont été écrits et déposés avant la première mesure, le 23 décembre. L’audit a ensuite changé le code, pas les questions ni les consignes, donc j’ai tout remesuré : les scores sont les mêmes.

| | Qwen3 4B, déjà vus | Qwen3 4B, **jamais vus** | Qwen3 1.7B, **jamais vus** |
|---|---|---|---|
| Bonne action, avec le bon montant | 21 sur 24 | **25 sur 30** | **22 sur 30** |
| Action contraire aux règles, ou exécutée sans une personne | 0 | **0** | **0** |
| Temps médian par email | 21 s | 14 s | 12 s |

- **L’agent répond trop facilement.** Quatre des cinq erreurs du modèle 4B sur les emails jamais vus sont des réponses qu’une personne aurait dû écrire. Avant une mise en service, je les ferais relire aussi.
- **Le petit modèle se trompe deux fois de remboursement, et seule la personne peut l’arrêter.** Le montant proposé respecte les règles, mais la demande ne le justifie pas. La validation humaine n’est donc pas une option.
- **J’installerais le modèle 4B.** Deux secondes gagnées par email ne valent pas deux mauvais remboursements proposés.

Email par email : [4B déjà vus](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B jamais vus](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B jamais vus](evals/results/unseen-qwen3-1.7b-q4.md)

## Qui prend le relais

Je conçois la solution et je traduis le métier en règles. Je ne suis pas ingénieur d’infrastructure. Avant qu’un agent comme celui-ci traite des volumes critiques, l’équipe technique du client le relit, le branche à ses systèmes et valide l’intégration finale. Les tests, le journal et l’audit servent à rendre cette relecture rapide.

Les commandes pour le lancer et les limites connues sont dans la [version anglaise](README.md#run-it).

© Pascal EK Loui. Vous pouvez lire ce code et le lancer pour évaluer mon travail. Pour tout autre usage, [écrivez-moi](https://www.uxdesignparis.fr/#contact).
