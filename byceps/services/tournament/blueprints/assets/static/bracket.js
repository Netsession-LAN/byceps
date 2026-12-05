/* Bracket view: fullscreen toggle, participant highlighting, and the
   bracket canvases (drawn by bracket_canvas.js, loaded before). */
(() => {
  const bracketView = document.querySelector('.tournament-bracket-view');
  if (!bracketView) {
    return;
  }

  const bracket = bracketView.querySelector('.tournament-bracket');
  if (!bracket) {
    return;
  }

  const fullscreenToggle = bracket.querySelector(
    '[data-action="toggle-bracket-fullscreen"]'
  );
  const canvases = Array.from(
    bracket.querySelectorAll('.tournament-bracket-canvas')
  );
  const swissBoards = Array.from(
    bracket.querySelectorAll('.tournament-swiss-board')
  );
  if (!canvases.length && !swissBoards.length) {
    return;
  }

  const isBracketExpanded = () =>
    bracketView.classList.contains('is-expanded');
  const updateFullscreenUi = () => {
    if (!fullscreenToggle) {
      return;
    }

    const expanded = isBracketExpanded();
    bracket.classList.toggle('is-fullscreen', expanded);
    fullscreenToggle.setAttribute('aria-pressed', expanded ? 'true' : 'false');
  };
  const setBracketExpanded = (expanded) => {
    bracketView.classList.toggle('is-expanded', expanded);
    document.body.classList.toggle('tournament-bracket-expanded', expanded);
    updateFullscreenUi();
    window.dispatchEvent(new Event('resize'));
  };
  if (fullscreenToggle) {
    fullscreenToggle.hidden = false;
    fullscreenToggle.addEventListener('click', (event) => {
      event.preventDefault();
      setBracketExpanded(!isBracketExpanded());
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && isBracketExpanded()) {
        setBracketExpanded(false);
      }
    });
    updateFullscreenUi();
  }

  let highlightedParticipantId = null;
  const clearHighlights = () => {
    bracket
      .querySelectorAll(
        '.tournament-bracket-slot.is-highlighted, .tournament-swiss-match-slot.is-highlighted, .tournament-swiss-outcome-entry.is-highlighted'
      )
      .forEach((slot) => {
        slot.classList.remove('is-highlighted');
      });
  };
  const highlightParticipantPath = (participantId) => {
    clearHighlights();
    if (!participantId) {
      return;
    }
    bracket
      .querySelectorAll(
        `.tournament-bracket-slot[data-participant-id="${participantId}"], .tournament-swiss-match-slot[data-participant-id="${participantId}"], .tournament-swiss-outcome-entry[data-participant-id="${participantId}"]`
      )
      .forEach((slot) => {
        slot.classList.add('is-highlighted');
      });
  };
  const setParticipantHighlight = (participantId) => {
    const normalized = participantId || null;
    if (normalized === highlightedParticipantId) {
      return;
    }
    highlightedParticipantId = normalized;
    if (!normalized) {
      clearHighlights();
      return;
    }
    highlightParticipantPath(normalized);
  };

  canvases.forEach((canvas) => {
    window.nsTourneyBracketCanvas(canvas, {
      bracket,
      canvases,
      getHighlightedParticipantId: () => highlightedParticipantId,
      highlightParticipantPath,
      setParticipantHighlight,
    });
  });

  swissBoards.forEach((board) => {
    board.addEventListener('pointermove', (event) => {
      if (!(event.target instanceof Element)) {
        return;
      }

      const slot = event.target.closest(
        '.tournament-swiss-match-slot[data-participant-id], .tournament-swiss-outcome-entry[data-participant-id]'
      );
      setParticipantHighlight(slot?.dataset.participantId || null);
    });

    board.addEventListener('pointerleave', () => {
      setParticipantHighlight(null);
    });
  });
})();
