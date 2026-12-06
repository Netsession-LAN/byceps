/* Swiss boards: lay out the record blocks and draw their connectors
   (public bracket page and admin stage view). The parts are loaded
   before: swiss_boards_common.js, swiss_boards_columns.js and
   swiss_boards_layout.js. */
{
  const parts = window.nsTourneySwissBoardParts;

  const toBoardRect = (element, stage) => {
    let left = 0;
    let top = 0;
    let current = element;
    while (current && current !== stage) {
      left += current.offsetLeft;
      top += current.offsetTop;
      current = current.offsetParent;
    }
    return {
      left,
      top,
      right: left + element.offsetWidth,
      bottom: top + element.offsetHeight,
      width: element.offsetWidth,
      height: element.offsetHeight,
    };
  };

  const collectLineNodes = (stage) => {
    const nodes = new Map();
    stage.querySelectorAll('.tournament-swiss-column').forEach((column, columnIndex) => {
      column.querySelectorAll('[data-swiss-node-id]').forEach((element) => {
        nodes.set(element.dataset.swissNodeId, { element, columnIndex });
      });
    });
    return nodes;
  };

  const resizeLines = (svg, stage) => {
    const boardWidth = Math.max(stage.scrollWidth, stage.clientWidth);
    const boardHeight = Math.max(stage.scrollHeight, stage.clientHeight);
    svg.setAttribute('width', String(boardWidth));
    svg.setAttribute('height', String(boardHeight));
    svg.setAttribute('viewBox', `0 0 ${boardWidth} ${boardHeight}`);
    svg.replaceChildren();
  };

  const drawLine = (svg, sourceRect, targetRect) => {
    const x1 = sourceRect.right;
    const y1 = sourceRect.top + (sourceRect.height / 2);
    const x2 = targetRect.left;
    const y2 = targetRect.top + (targetRect.height / 2);
    const xMidRaw = Math.round(
      x1 + ((x2 - x1) / 2)
    );
    const xMid = Math.max(x1 + 10, Math.min(x2 - 10, xMidRaw));

    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('class', 'tournament-swiss-line');
    path.setAttribute('d', `M ${x1} ${y1} H ${xMid} V ${y2} H ${x2}`);
    svg.append(path);
  };

  const drawSourceLines = (source, lines) => {
    const sourceRect = toBoardRect(source, lines.stage);
    const sourceNode = lines.nodes.get(source.dataset.swissNodeId);
    const sourceTargets = [
      source.dataset.swissWinnerTargetId,
      source.dataset.swissLoserTargetId,
    ].filter(Boolean);

    sourceTargets.forEach((targetId) => {
      const targetNode = lines.nodes.get(targetId);
      if (!targetNode || !sourceNode) {
        return;
      }

      drawLine(lines.svg, sourceRect, toBoardRect(targetNode.element, lines.stage));
    });
  };

  const drawSwissLines = (board) => {
    const stage = parts.stageOf(board);
    const svg = stage.querySelector('.tournament-swiss-lines');
    if (!svg) {
      return;
    }

    const nodes = collectLineNodes(stage);
    resizeLines(svg, stage);

    const lines = { stage, svg, nodes };
    stage.querySelectorAll('[data-swiss-winner-target-id], [data-swiss-loser-target-id]').forEach((source) => {
      drawSourceLines(source, lines);
    });
  };

  const initSwissBoards = () => {
    const boards = Array.from(
      document.querySelectorAll('.tournament-swiss-board')
    );
    if (!boards.length) {
      return;
    }

    const redraw = () => {
      boards.forEach((board) => {
        parts.layoutSwissBoard(board);
        drawSwissLines(board);
      });
    };

    window.addEventListener('resize', () => {
      window.requestAnimationFrame(redraw);
    });
    window.setTimeout(() => window.requestAnimationFrame(redraw), 160);
  };

  initSwissBoards();
}
