/* Bracket view: fullscreen toggle, participant highlighting, and the
   bracket canvases (drawn by bracket_canvas.js, loaded before). */
{
  const isBracketExpanded = (view) =>
    view.bracketView.classList.contains('is-expanded');

  const updateFullscreenUi = (view) => {
    const expanded = isBracketExpanded(view);
    view.bracket.classList.toggle('is-fullscreen', expanded);
    view.fullscreenToggle.setAttribute('aria-pressed', String(expanded));
  };

  const setBracketExpanded = (view, expanded) => {
    view.bracketView.classList.toggle('is-expanded', expanded);
    document.body.classList.toggle('tournament-bracket-expanded', expanded);
    updateFullscreenUi(view);
    window.dispatchEvent(new Event('resize'));
  };

  const toggleBracketExpanded = (view, event) => {
    event.preventDefault();
    setBracketExpanded(view, !isBracketExpanded(view));
  };

  const collapseBracketOnEscape = (view, event) => {
    if (event.key === 'Escape' && isBracketExpanded(view)) {
      setBracketExpanded(view, false);
    }
  };

  const setupFullscreenToggle = (view) => {
    if (!view.fullscreenToggle) {
      return;
    }

    view.fullscreenToggle.hidden = false;
    view.fullscreenToggle.addEventListener('click', (event) =>
      toggleBracketExpanded(view, event)
    );
    document.addEventListener('keydown', (event) =>
      collapseBracketOnEscape(view, event)
    );
    updateFullscreenUi(view);
  };

  const clearHighlights = (bracket) => {
    bracket
      .querySelectorAll(
        '.tournament-bracket-slot.is-highlighted, .tournament-swiss-match-slot.is-highlighted, .tournament-swiss-outcome-entry.is-highlighted'
      )
      .forEach((slot) => {
        slot.classList.remove('is-highlighted');
      });
  };

  const highlightParticipantPath = (bracket, participantId) => {
    clearHighlights(bracket);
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

  const setParticipantHighlight = (view, participantId) => {
    const normalized = participantId || null;
    if (normalized === view.highlightedParticipantId) {
      return;
    }
    view.highlightedParticipantId = normalized;
    highlightParticipantPath(view.bracket, normalized);
  };

  const setupCanvases = (view, canvases) => {
    canvases.forEach((canvas) => {
      window.nsTourneyBracketCanvas(canvas, {
        bracket: view.bracket,
        canvases,
        getHighlightedParticipantId: () => view.highlightedParticipantId,
        highlightParticipantPath: (participantId) =>
          highlightParticipantPath(view.bracket, participantId),
        setParticipantHighlight: (participantId) =>
          setParticipantHighlight(view, participantId),
      });
    });
  };

  const highlightParticipantUnderPointer = (view, event) => {
    if (!(event.target instanceof Element)) {
      return;
    }

    const slot = event.target.closest(
      '.tournament-swiss-match-slot[data-participant-id], .tournament-swiss-outcome-entry[data-participant-id]'
    );
    setParticipantHighlight(view, slot?.dataset.participantId || null);
  };

  const setupSwissBoards = (view, swissBoards) => {
    swissBoards.forEach((board) => {
      board.addEventListener('pointermove', (event) =>
        highlightParticipantUnderPointer(view, event)
      );
      board.addEventListener('pointerleave', () =>
        setParticipantHighlight(view, null)
      );
    });
  };

  const initBracketView = () => {
    const bracketView = document.querySelector('.tournament-bracket-view');
    const bracket = bracketView?.querySelector('.tournament-bracket');
    if (!bracket) {
      return;
    }

    const canvases = Array.from(
      bracket.querySelectorAll('.tournament-bracket-canvas')
    );
    const swissBoards = Array.from(
      bracket.querySelectorAll('.tournament-swiss-board')
    );
    if (!canvases.length && !swissBoards.length) {
      return;
    }

    const view = {
      bracketView,
      bracket,
      fullscreenToggle: bracket.querySelector(
        '[data-action="toggle-bracket-fullscreen"]'
      ),
      highlightedParticipantId: null,
    };
    setupFullscreenToggle(view);
    setupCanvases(view, canvases);
    setupSwissBoards(view, swissBoards);
  };

  initBracketView();
}
