#!/bin/bash
GIT_ASKPASS="" GIT_TERMINAL_PROMPT=0 \
  git push "https://${GITHUB_PERSONAL_ACCESS_TOKEN}@github.com/markincoder/RAG_telegram.git" "$(git branch --show-current)"
echo "Done!"
