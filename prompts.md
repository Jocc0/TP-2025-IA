« Comment intégrer proprement tous mes fichiers XML de livres dans la base de données SQLite en veillant à ce que chaque livre soit correctement relié à ses sections et à ses choix narratifs, avec un identifiant unique par langue (en, fr, es) ? »

« J’ai des fichiers XML en espagnol dans un répertoire distinct : quelle est la procédure la plus fiable pour les ingérer dans la même base que les livres anglais déjà présents, sans provoquer de doublons ou d’incohérences dans les relations entre livres, sections et choix ? »

« Comment vérifier après ingestion que mes livres sont bien stockés avec le champ lang correct, que toutes les sections et choix ont été importés, et que les liens (target_section_id) pointent correctement vers les bonnes sections de la même langue ? »

« Quelle est la meilleure manière d’organiser la gestion multilingue (EN/FR/ES) dans mon site Flask, afin que les labels (page de garde, règles, table des matières, carte) soient centralisés dans un seul module Python et traduits dynamiquement selon la langue active ? »

« Comment puis-je faire en sorte que le site propose un sélecteur de langue (EN · FR · ES), placé en haut de la page, qui permette de recharger immédiatement la même ressource (livre, section, règles, etc.) dans la langue choisie, sans casser la navigation ? »

« Si certains livres n’existent qu’en anglais et pas en espagnol ou en français, comment gérer proprement l’affichage pour éviter de montrer des livres “vides”, et informer l’utilisateur que la ressource n’est pas encore disponible dans la langue sélectionnée ? »

« Lorsque je dois traduire le contenu anglais vers le français ou l’espagnol pour compléter les données, quel traducteur automatique (Google Translate via deep_translator, DeepL API…) offre le meilleur compromis entre qualité linguistique, simplicité d’intégration et conformité aux consignes du TP ? »

« Comment relier automatiquement chaque illustration (cover, images internes, décorations) à son livre et à ses sections, en tenant compte du fait que les images peuvent se trouver dans plusieurs répertoires (images-test, images, es/images), et en définissant une stratégie de recherche hiérarchisée pour trouver la meilleure variante disponible (png, jpeg, gif, etc.) ? »

« Pourquoi certaines covers de livres ne s’affichent-elles pas actuellement, et comment configurer correctement les racines d’images (IMAGE_ROOTS, LANG_IMAGE_ROOTS) dans mon config.py sous Windows afin que Flask retrouve bien les chemins attendus ? »

« Les images espagnoles sont moins nombreuses que les anglaises : comment garantir que l’application affiche les illustrations disponibles (même partielles) sans générer d’erreur, et qu’elle utilise une image de remplacement (no-cover.png) si aucune cover n’existe ? »

« Comment puis-je modifier mes routes Flask pour que l’index des livres affiche par défaut uniquement les livres anglais (/books/en/), tout en permettant à l’utilisateur de basculer vers l’affichage français ou espagnol via un bouton de langue ? »

« Quelle est la structure idéale des routes Flask (/books/<lang>/, /books/<series>/<code>/<lang>/title, /books/<series>/<code>/<lang>/regles, etc.) pour que la navigation soit cohérente, extensible, et qu’elle corresponde bien aux consignes du TP ? »

« Si j’obtiens une erreur BuildError indiquant que l’endpoint main.books n’existe plus, comment corriger mes redirections et alias d’endpoints pour que la racine / renvoie toujours vers /books/en/ sans casser les anciens liens ? »

« Comment améliorer l’interface utilisateur pour que les pages index affichent uniquement les livres de la langue sélectionnée, présentés sous forme de cartes avec leur cover, leur titre et un lien direct vers la page de garde du livre ? »
