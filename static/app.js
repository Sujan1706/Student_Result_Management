function addAssignmentRow(containerId) {
  const container = document.getElementById(containerId);
  const row = document.createElement('div');
  row.className = 'actions';
  row.innerHTML = `
    <input type="number" step="0.01" name="assignment_score[]" placeholder="Score" style="width:120px"> 
    <input type="number" step="0.01" name="assignment_max[]" placeholder="Max" style="width:120px"> 
    <button type="button" class="btn danger" onclick="this.parentElement.remove()">Remove</button>
  `;
  container.appendChild(row);
}