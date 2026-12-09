% rebase('base.tpl', title='Home', query=query, show_search_bar=False)
<section class="hero">
  <h1>Search Engine</h1>
  <form action="/search" method="get" role="search">
    <input type="search" name="q" placeholder="Search {{document_count}} documents" aria-label="Search" maxlength="{{max_query_length}}" autofocus required>
    <button type="submit">Search</button>
  </form>
  <p class="muted">{{document_count}} document{{'' if document_count == 1 else 's'}} indexed. <a href="/documents/new">Add one</a>.</p>
</section>
