/* One bracket canvas: positions the match cards per round, draws the
   connector lines, handles density and highlighting on hover. Called by
   bracket.js for every canvas (public bracket page and admin stage view).
   The parts are loaded before: bracket_canvas_cards.js,
   bracket_canvas_connections.js, bracket_canvas_positions.js and
   bracket_canvas_layout.js. */
{
  const parts = window.nsTourneyBracketCanvasParts;

  const scheduleLayout = (view) => {
    requestAnimationFrame(() => parts.layoutBracket(view));
  };

  const setDensity = (view, density) => {
    view.stage.classList.remove(
      'is-density-ultra',
      'is-density-compact',
      'is-density-comfortable'
    );
    view.stage.classList.add(`is-density-${density}`);

    scheduleLayout(view);
  };

  const bindLayoutTriggers = (view, canvas) => {
    if (window.ResizeObserver) {
      const resizeObserver = new ResizeObserver(() => {
        scheduleLayout(view);
      });
      resizeObserver.observe(canvas);
    }
    window.addEventListener('resize', () => {
      scheduleLayout(view);
    });
  };

  const bindHighlighting = (view) => {
    const { setParticipantHighlight } = view.api;

    view.stage.addEventListener('pointermove', (event) => {
      if (!(event.target instanceof Element)) {
        return;
      }

      const slot = event.target.closest('.tournament-bracket-slot[data-participant-id]');
      setParticipantHighlight(slot?.dataset.participantId || null);
    });

    view.stage.addEventListener('pointerleave', () => {
      setParticipantHighlight(null);
    });
  };

  const bindCardLink = (card) => {
    const url = card.dataset.matchUrl;

    if (!url) {
      return;
    }
    card.addEventListener('click', (event) => {
      event.preventDefault();
      window.location.href = url;
    });
    card.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        window.location.href = url;
      }
    });
  };

  window.nsTourneyBracketCanvas = (canvas, api) => {
    const stage = canvas.querySelector('.tournament-bracket-stage');
    if (!stage) {
      return;
    }
    const rounds = Array.from(stage.querySelectorAll('.tournament-bracket-round'));
    if (!rounds.length) {
      return;
    }

    const view = {
      api,
      stage,
      rounds,
      svg: canvas.querySelector('.tournament-bracket-lines'),
      isFlatout2Bracket: stage.classList.contains('tournament-bracket-stage--flatout2'),
    };

    bindLayoutTriggers(view, canvas);
    bindHighlighting(view);
    stage.querySelectorAll('.tournament-bracket-match-card').forEach((card) => {
      bindCardLink(card);
    });

    setDensity(view, 'comfortable');
    window.setTimeout(() => scheduleLayout(view), 140);
  };
}
