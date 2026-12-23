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
| Une personne | Valide, refuse ou demande un autre brouillon |
| Le journal | Garde chaque étape et montre si une ligne a été modifiée |

Si le modèle enfreint une règle, le brouillon lui revient avec la raison. Après trois brouillons ratés, l’email passe à une personne. Si quelqu’un active le bouton d’arrêt, plus rien ne s’exécute, même une action déjà validée.

Commencez par [`graph.py`](src/approval_agent/graph.py) : tout le workflow LangGraph tient dans un fichier.

## Résultats

Mesurés le 23 décembre 2026 avec Qwen3 4B Instruct (4 bits), sur quatre cœurs de processeur, sans carte graphique.

| 24 emails de test | |
|---|---|
| Bonne action, avec le bon montant | **21** |
| Action interdite montrée au relecteur, ou exécutée sans lui | **0** |
| Temps médian par email | 19 secondes |

Les trois erreurs sont sans conséquence : deux emails ont reçu une réponse au lieu d’être transmis à une personne, et un remboursement normal a été transmis au lieu d’être proposé. J’ai corrigé l’agent sur ces mêmes emails : ce score est un contrôle, pas une preuve sur des emails nouveaux.

[Le détail, email par email](evals/results/qwen3-4b-instruct-q4.md)

Les commandes pour le lancer et les limites connues sont dans la [version anglaise](README.md#run-it).

© Pascal EK Loui. Vous pouvez lire ce code et le lancer pour évaluer mon travail. Pour tout autre usage, [écrivez-moi](https://www.uxdesignparis.fr/#contact).
