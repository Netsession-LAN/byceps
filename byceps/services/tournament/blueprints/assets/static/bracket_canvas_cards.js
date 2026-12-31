/* Bracket canvas parts: match cards grouped per round and shared helpers.
   Loaded before bracket_canvas.js. */
{
  window.nsTourneyBracketCanvasParts = window.nsTourneyBracketCanvasParts || {};
  const parts = window.nsTourneyBracketCanvasParts;

  const parseIntData = (value, fallback) =>
    Number.parseInt(value || fallback, 10);

  const average = (values) =>
    values.reduce((sum, value) => sum + value, 0) / values.length;

  const baseTopOf = (metrics) =>
    metrics.titleHeight + metrics.roundPadding + metrics.headerGap;

  const isForwardConnection = (sourceCard, targetCard) => {
    const sourceRoundIndex = parseIntData(sourceCard.dataset.roundIndex, '-1');
    const targetRoundIndex = parseIntData(targetCard.dataset.roundIndex, '-1');
    return !(
      Number.isFinite(sourceRoundIndex)
      && Number.isFinite(targetRoundIndex)
      && sourceRoundIndex >= targetRoundIndex
    );
  };

  const addCardToMaps = (card, cardsByRound, cardsById) => {
    if (card.dataset.matchId) {
      cardsById.set(card.dataset.matchId, card);
    }

    const roundIndex = parseIntData(card.dataset.roundIndex, '-1');
    if (!Number.isFinite(roundIndex) || roundIndex < 0) {
      return;
    }

    if (!cardsByRound.has(roundIndex)) {
      cardsByRound.set(roundIndex, []);
    }
    cardsByRound.get(roundIndex).push(card);
  };

  const compareRoundMatchIndex = (a, b) =>
    parseIntData(a.dataset.roundMatchIndex, '0')
    - parseIntData(b.dataset.roundMatchIndex, '0');

  const buildCardsByRound = (stage) => {
    const cardsByRound = new Map();
    const cardsById = new Map();

    stage.querySelectorAll('.tournament-bracket-match-card').forEach((card) => {
      addCardToMaps(card, cardsByRound, cardsById);
    });

    cardsByRound.forEach((cards) => {
      cards.sort(compareRoundMatchIndex);
    });

    return { cardsByRound, cardsById };
  };

  Object.assign(parts, {
    parseIntData,
    average,
    baseTopOf,
    isForwardConnection,
    buildCardsByRound,
  });
}
