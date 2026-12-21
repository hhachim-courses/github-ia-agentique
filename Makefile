# La porte d'entrée de la formation. Tapez `make` pour savoir quoi faire.
PYTHON = $(shell test -x .venv/bin/python && echo .venv/bin/python || echo python3)
.DEFAULT_GOAL := suite
.PHONY: suite aide installer parcours creer verifier fait corrige oublier nettoyer runner modele suivant mode pas-a-pas jouer-pas-a-pas

suite: .venv/pret
	@$(PYTHON) scripts/formation.py

# Créé tout seul à la première commande : un environnement Python avec une seule bibliothèque.
.venv/pret:
	@echo "Première fois : préparation de l'environnement Python…"
	@python3 -c 'import sys; sys.exit("Il faut Python 3.11 ou plus. Sur Mac : brew install python" if sys.version_info < (3, 11) else 0)'
	@python3 -m venv --clear .venv && .venv/bin/python -m pip install -q --disable-pip-version-check pyyaml==6.0.3 && touch .venv/pret
installer: .venv/pret

aide:
	@echo "Suivre la formation"
	@echo "  make                        où j'en suis, et ce qu'il y a à faire maintenant"
	@echo "  make suivant                valide l'étape en cours et montre la suivante"
	@echo "  make parcours P=complet     choisir son parcours"
	@echo "  make mode M=pas-a-pas       chaque geste est donné  (M=autonome : l'énoncé et ses indices)"
	@echo "  make pas-a-pas              bloqué ? les gestes de l'exercice en cours  (A=<atelier> E=2 pour un autre)"
	@echo "  make creer A=<atelier>      crée votre dépôt d'exercice sur GitHub  (PRIVE=1 pour le créer privé)"
	@echo "  make verifier A=<atelier>   contrôle votre travail, sans IA  (E=2 pour un seul exercice)"
	@echo "  make corrige A=<atelier>    compare votre travail au corrigé  (APPLIQUER=1 pour le copier)"
	@echo "  make fait A=<atelier>       vérifie tout l'atelier d'un coup et le note"
	@echo "  make nettoyer A=<atelier>   supprime le dépôt d'exercice, après confirmation"
	@echo "  make oublier                efface la progression"
	@echo
	@echo "Sans crédit ni forfait (il faut Docker)"
	@echo "  make runner A=<atelier>     prête votre machine aux workflows de ce dépôt  (N=2 pour deux jobs à la fois)"
	@echo "  make modele                 prépare un modèle local pour Copilot CLI  (M=qwen3:4b pour en changer)"

suivant: .venv/pret
	@$(PYTHON) scripts/formation.py suivant
mode: .venv/pret
	@$(PYTHON) scripts/formation.py mode -m "$(M)"
pas-a-pas: .venv/pret
	@$(PYTHON) scripts/formation.py pas-a-pas -a "$(A)" $(if $(E),-e $(E))
jouer-pas-a-pas: .venv/pret
	@$(PYTHON) scripts/guide.py jouer -a "$(A)" $(if $(E),-e $(E))
parcours: .venv/pret
	@$(PYTHON) scripts/formation.py parcours -p "$(P)"
creer: .venv/pret
	@$(PYTHON) scripts/formation.py creer -a "$(A)" $(if $(PRIVE),--prive)
verifier: .venv/pret
	@$(PYTHON) scripts/formation.py verifier -a "$(A)" $(if $(E),-e $(E))
fait: .venv/pret
	@$(PYTHON) scripts/formation.py fait -a "$(A)"
corrige: .venv/pret
	@$(PYTHON) scripts/formation.py corrige -a "$(A)" $(if $(APPLIQUER),--appliquer)
oublier: .venv/pret
	@$(PYTHON) scripts/formation.py oublier
nettoyer: .venv/pret
	@$(PYTHON) scripts/formation.py nettoyer -a "$(A)"
runner: .venv/pret
	@depot=$$($(PYTHON) scripts/formation.py runner -a "$(A)") && gh variable set RUNNER -b local -R "$$depot" \
	  && trap 'gh variable delete RUNNER -R "'$$depot'"' EXIT && ./runner/runner.sh "$$depot" $(or $(N),1)
modele:
	@./runner/modele.sh $(M)
