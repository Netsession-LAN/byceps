/* Swiss board parts: shared helpers, the record block graph and the row
   scale. Loaded before swiss_boards.js. */
{
  window.nsTourneySwissBoardParts = window.nsTourneySwissBoardParts || {};
  const parts = window.nsTourneySwissBoardParts;

  const stageOf = (board) =>
    board.querySelector('.tournament-swiss-stage') || board;

  const columnBody = (column) =>
    column.querySelector('.tournament-swiss-column-body');

  const blocksOf = (body) =>
    Array.from(body.querySelectorAll('[data-swiss-node-id]'));

  const topOf = (block) =>
    Number.parseFloat(block.style.top || '0') || 0;

  const fitBodyHeight = (body, blocks) => {
    const bodyHeight = blocks.reduce((maxBottom, block) => {
      return Math.max(maxBottom, topOf(block) + block.offsetHeight);
    }, 0);
    body.style.height = `${Math.max(128, Math.ceil(bodyHeight))}px`;
  };

  const average = (values) =>
    values.reduce((sum, value) => sum + value, 0) / values.length;

  const getTopWithinStage = (element, stage) => {
    let top = 0;
    let current = element;
    while (current && current !== stage) {
      top += current.offsetTop;
      current = current.offsetParent;
    }
    return top;
  };

  const readGap = (board) =>
    Number.parseFloat(
      getComputedStyle(board).getPropertyValue('--tournament-swiss-block-gap')
    ) || 12;

  const rowPositionOf = (element) =>
    Number.parseFloat(element.dataset.swissRowPosition || '0');

  const collectNodes = (columns) => {
    const nodes = new Map();
    columns.forEach((column, columnIndex) => {
      const body = columnBody(column);
      if (!body) {
        return;
      }

      blocksOf(body).forEach((block, blockIndex) => {
        nodes.set(block.dataset.swissNodeId, {
          element: block,
          body,
          columnIndex,
          blockIndex,
        });
      });
    });
    return nodes;
  };

  const collectIncoming = (nodes) => {
    const incomingIdsByTargetId = new Map();
    nodes.forEach(({ element }, nodeId) => {
      [element.dataset.swissWinnerTargetId, element.dataset.swissLoserTargetId]
        .filter(Boolean)
        .forEach((targetId) => {
          if (!incomingIdsByTargetId.has(targetId)) {
            incomingIdsByTargetId.set(targetId, []);
          }
          incomingIdsByTargetId.get(targetId).push(nodeId);
        });
    });
    return incomingIdsByTargetId;
  };

  const naturalColumnHeight = (column, gap) => {
    const body = columnBody(column);
    if (!body) {
      return 0;
    }
    const blocks = blocksOf(body);
    if (!blocks.length) {
      return 0;
    }
    return blocks.reduce((sum, block, index) => {
      return sum + block.offsetHeight + (index > 0 ? gap : 0);
    }, 0);
  };

  const buildRowScale = (nodes, columns, gap) => {
    const rowPositions = Array.from(nodes.values()).map(({ element }) =>
      rowPositionOf(element)
    );
    const minRowPosition = Math.min(...rowPositions);
    const maxRowPosition = Math.max(...rowPositions);
    const maxBlockHeight = Math.max(
      ...Array.from(nodes.values()).map(({ element }) => element.offsetHeight),
      54
    );
    const naturalBoardHeight = Math.max(
      ...columns.map((column) => naturalColumnHeight(column, gap)),
      maxBlockHeight
    );
    const rowSpan = Math.max(1, maxRowPosition - minRowPosition);
    return {
      baseCenter: maxBlockHeight / 2,
      minRowPosition,
      rowPitch: Math.max(
        maxBlockHeight * 0.3,
        naturalBoardHeight / (rowSpan + 6)
      ),
    };
  };

  const rowCenterFor = (scale, rowPosition) =>
    scale.baseCenter + ((rowPosition - scale.minRowPosition) * scale.rowPitch);

  Object.assign(parts, {
    stageOf,
    columnBody,
    blocksOf,
    topOf,
    fitBodyHeight,
    average,
    getTopWithinStage,
    readGap,
    rowPositionOf,
    collectNodes,
    collectIncoming,
    buildRowScale,
    rowCenterFor,
  });
}
