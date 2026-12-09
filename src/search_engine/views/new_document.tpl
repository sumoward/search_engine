% rebase('base.tpl', title='Add document', query=query, show_search_bar=True)
<h1>Add a document</h1>
% if error:
<p class="error" role="alert">{{error}}</p>
% end
<form id="document-form" class="document-form" action="/documents" method="post">
  <input type="hidden" name="csrf_token" value="{{csrf_token}}">
  <label>Title <input type="text" name="title" value="{{form.get('title', '')}}" maxlength="200" required></label>
  <label>URL (optional) <input type="url" name="url" value="{{form.get('url', '')}}" maxlength="2000" placeholder="https://example.com"></label>
  <label>Body <textarea name="body" rows="10" maxlength="20000" required>{{form.get('body', '')}}</textarea></label>
  <button type="submit">Add document</button>
</form>
