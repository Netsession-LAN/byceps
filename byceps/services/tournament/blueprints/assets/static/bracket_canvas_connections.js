/* Bracket canvas parts: the connections between match cards, from the
   explicit source links of the slots or, for simple brackets, from the
   card order of the previous round. Loaded before bracket_canvas.js. */
{
  window.nsTourneyBracketCanvasParts = window.nsTourneyBracketCanvasParts || {};
  const parts = window.nsTourneyBracketCanvasParts;

  const hasConnectionEnds = (connection) =>
    Boolean(
      connection.sourceMatchId
      && connection.targetMatchId
      && connection.sourceCard
      && connection.targetCard
    );

  const connectionKey = (connection) => {
    const slotNo = connection.targetSlot
      ? parts.parseIntData(connection.targetSlot.dataset.slotNo, '0')
      : 0;
    return `${connection.sourceMatchId}|${connection.targetMatchId}|${slotNo}`;
  };

  const pushConnection = (state, connection) => {
    if (
      !hasConnectionEnds(connection)
      || connection.sourceMatchId === connection.targetMatchId
      || !parts.isForwardConnection(connection.sourceCard, connection.targetCard)
    ) {
      return false;
    }

    const key = connectionKey(connection);
    if (state.connectionKeys.has(key)) {
      return false;
    }
    state.connectionKeys.add(key);

    state.connections.push(connection);
    return true;
  };

  const pushExplicitConnections = (state, cardsById, target, sourceSlots) => {
    let hasValidExplicitConnections = false;
    sourceSlots.forEach((slot) => {
      const sourceMatchId = slot.dataset.sourceMatchId;
      const sourceCard = sourceMatchId
        ? cardsById.get(sourceMatchId) || null
        : null;
      const pushed = pushConnection(state, {
        sourceMatchId,
        targetMatchId: target.matchId,
        sourceCard,
        targetCard: target.card,
        targetSlot: slot,
      });
      if (pushed) {
        hasValidExplicitConnections = true;
      }
    });
    return hasValidExplicitConnections;
  };

  const pushFallbackSource = (state, target, sourceCard, targetSlot) => {
    if (sourceCard?.dataset.matchId) {
      pushConnection(state, {
        sourceMatchId: sourceCard.dataset.matchId,
        targetMatchId: target.matchId,
        sourceCard,
        targetCard: target.card,
        targetSlot,
      });
    }
  };

  const pushFallbackConnections = (state, cardsByRound, target) => {
    const previousRoundCards = cardsByRound.get(target.roundIndex - 1) || [];
    const slots = target.slots;
    pushFallbackSource(
      state,
      target,
      previousRoundCards[target.index * 2],
      slots[0] || null
    );
    pushFallbackSource(
      state,
      target,
      previousRoundCards[target.index * 2 + 1],
      slots[1] || slots[0] || null
    );
  };

  const connectTargetCard = (state, maps, target) => {
    const explicitSourceSlots = target.slots.filter(
      (slot) => slot.dataset.sourceMatchId
    );
    if (
      explicitSourceSlots.length
      && pushExplicitConnections(state, maps.cardsById, target, explicitSourceSlots)
    ) {
      return;
    }

    if (target.roundIndex <= 0) {
      return;
    }

    pushFallbackConnections(state, maps.cardsByRound, target);
  };

  const buildConnections = (cardsByRound, cardsById) => {
    const state = { connections: [], connectionKeys: new Set() };
    const maps = { cardsByRound, cardsById };

    cardsByRound.forEach((cards, roundIndex) => {
      cards.forEach((card, index) => {
        if (card.dataset.noConnectors === 'true' || !card.dataset.matchId) {
          return;
        }

        connectTargetCard(state, maps, {
          card,
          index,
          roundIndex,
          matchId: card.dataset.matchId,
          slots: Array.from(card.querySelectorAll('.tournament-bracket-slot')),
        });
      });
    });

    return state.connections;
  };

  parts.buildConnections = buildConnections;
}
